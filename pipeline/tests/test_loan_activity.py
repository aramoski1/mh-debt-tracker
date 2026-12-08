"""Maricopa loan-activity sweep and seller carryback detection. No network: documents are built by hand."""
from datetime import date, timedelta

from mhdebt import jobs
from mhdebt.sources import maricopa

PARCELS = [
    {"county": "maricopa", "apn": "145-10-001", "state": "AZ", "situs_address": "5600 N 43RD AVE",
     "situs_city": "PHOENIX", "situs_zip": "85019", "owner_name": "SAGUARO VISTA HOLDINGS LLC",
     "owner_mailing": "100 OCEAN AVE", "owner_city": "SANTA MONICA", "owner_state": "CA", "owner_zip": "90401",
     "land_use_code": "0840", "land_use_desc": "mhp", "lat": 33.5302, "lon": -112.1003,
     "last_sale_date": date(2009, 4, 2), "deed_number": "20090301234", "raw": {}},
    {"county": "maricopa", "apn": "200-01-001", "state": "AZ", "situs_address": "1 E MAIN ST",
     "situs_city": "MESA", "situs_zip": "85201", "owner_name": "BIG PARKS FUND LLC",
     "land_use_code": "0840", "land_use_desc": "mhp", "lat": 33.41, "lon": -111.83,
     "last_sale_date": date(2015, 1, 2), "deed_number": "20150000001", "raw": {}},
    {"county": "maricopa", "apn": "200-01-002", "state": "AZ", "situs_address": "9 W MAIN ST",
     "situs_city": "MESA", "situs_zip": "85201", "owner_name": "BIG PARKS FUND LLC",
     "land_use_code": "0850", "land_use_desc": "rv", "lat": 33.42, "lon": -111.85,
     "last_sale_date": date(2016, 1, 2), "deed_number": "20160000001", "raw": {}},
]


def _doc(num, t, when, names):
    return {"county": "maricopa", "recording_number": num, "doc_type": t, "doc_type_raw": t.upper(),
            "recording_date": when, "grantors": [], "grantees": names}


def test_sweep_links_owner_documents_and_replays_them(conn):
    jobs.ingest_parcels(conn, None, "maricopa", rows=[dict(p) for p in PARCELS])
    today = date.today()
    docs = [
        _doc("1", "deed_of_trust", date(2020, 5, 1), ["SAGUARO VISTA HOLDINGS LLC", "FIRST BANK OF AZ"]),
        _doc("2", "deed_of_trust", today - timedelta(days=2),
             ["SAGUARO VISTA HOLDINGS, L.L.C.", "PIONEER TITLE AGENCY", "WESTERN LIFE INSURANCE CO"]),
        _doc("3", "release", today - timedelta(days=1), ["FIRST BANK OF AZ", "SAGUARO VISTA HOLDINGS LLC"]),
        _doc("4", "deed_of_trust", today, ["JOHN SMITH", "HOMEOWNER BANK"]),            # not a park owner
        _doc("5", "deed_of_trust", today, ["BIG PARKS FUND LLC", "DEBT FUND LP"]),     # owns two parks
        _doc("6", "assignment", today, ["WESTERN LIFE INSURANCE CO", "NOTE BUYER LLC",
                                        "SAGUARO VISTA HOLDINGS LLC"]),
        _doc("7", "trustee_sale_notice", today, ["SAGUARO VISTA HOLDINGS LLC"]),        # not a loan type
    ]
    st = jobs.ingest_loan_activity_prepared(conn, docs)
    assert st["linked"] == 4 and st["unlinked_for_review"] == 1 and st["not_a_park_owner"] == 1
    multi = conn.execute("select park_id, raw from recorded_documents where recording_number='5'").fetchone()
    assert multi["park_id"] is None and len(multi["raw"]["candidate_parks"]) == 2

    jobs.build_county_loans(conn, today=today)
    loans = {r["source_loan_id"]: r["status"] for r in
             conn.execute("select source_loan_id, status from loans where source='county'").fetchall()}
    assert loans == {"maricopa:1": "released", "maricopa:2": "active"}
    kinds = {r["kind"] for r in conn.execute("select kind from alerts").fetchall()}
    assert {"new_loan", "loan_change"} <= kinds

    # Idempotent.
    jobs.ingest_loan_activity_prepared(conn, docs)
    assert conn.execute("select count(*) n from recorded_documents").fetchone()["n"] == 5


def test_seller_carryback():
    deed = {"doc_type": "deed", "grantees": ["HANSEN FAMILY TRUST", "SAGUARO VISTA HOLDINGS LLC"]}
    dt = {"doc_type": "deed_of_trust",
          "grantees": ["SAGUARO VISTA HOLDINGS LLC", "FIRST AMERICAN TITLE INSURANCE CO", "Hansen Family Trust"]}
    assert maricopa.seller_carryback(deed, dt, "SAGUARO VISTA HOLDINGS LLC") == "HANSEN FAMILY TRUST"
    bank = {"doc_type": "deed_of_trust", "grantees": ["SAGUARO VISTA HOLDINGS LLC", "COMMERCE BANK OF ARIZONA"]}
    assert maricopa.seller_carryback(deed, bank, "SAGUARO VISTA HOLDINGS LLC") is None
    assert maricopa.seller_carryback(None, dt, "SAGUARO VISTA HOLDINGS LLC") is None


def test_loan_codes_are_configurable():
    assert "DT" in jobs.LOAN_ACTIVITY_CODES
    assert {"release", "assignment", "modification", "deed_of_trust"} <= jobs.LOAN_ACTIVITY_TYPES
