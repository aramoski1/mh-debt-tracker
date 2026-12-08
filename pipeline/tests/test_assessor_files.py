"""Maricopa Assessor sales affidavit and mobile home files. Column names are guesses until the probe runs,
so these tests pin the matching rules, not the county's real layout."""
import zipfile
from datetime import date

from mhdebt import jobs
from mhdebt.sources import maricopa_files

PARCEL = {"county": "maricopa", "apn": "145-10-001", "state": "AZ", "situs_address": "5600 N 43RD AVE",
          "situs_city": "PHOENIX", "situs_zip": "85019", "owner_name": "SAGUARO VISTA HOLDINGS LLC",
          "land_use_code": "0840", "land_use_desc": "mhp", "lat": 33.53, "lon": -112.1,
          "last_sale_date": date(2025, 4, 2), "deed_number": "20250301234", "raw": {}}


def test_links_by_label():
    page = ('<html><body><a href="/file/sales.zip">Sales Affidavits Download (ZIP)</a>'
            '<a href="https://x.gov/mh.zip">Notice of Value Mobile Home Download (ZIP)</a></body></html>')
    links = maricopa_files.download_links(page)
    assert links == {"sales": "https://mcassessor.maricopa.gov/file/sales.zip", "mobile_home": "https://x.gov/mh.zip"}


def test_small_rules():
    assert maricopa_files.apn_key("145-10-001") == maricopa_files.apn_key("14510001")
    assert maricopa_files.site_address("5600 North 43rd Avenue Lot 12") == maricopa_files.site_address("5600 N 43RD AVE")
    assert maricopa_files.financing_kind("Seller Loan (Carryback)") == "seller_carryback"
    assert maricopa_files.financing_kind("New loan from financial institution") == "new_loan"
    assert maricopa_files.financing_kind("") is None


def test_ingest(conn, tmp_path):
    jobs.ingest_parcels(conn, None, "maricopa", rows=[dict(PARCEL)])
    sales = tmp_path / "sales.zip"
    with zipfile.ZipFile(sales, "w") as zf:
        zf.writestr("sales.csv", "APN,Sale Date,Sale Price,Grantor,Grantee,Method of Financing\n"
                                 "14510001,04/02/2025,6000000,HANSEN FAMILY TRUST,SAGUARO VISTA HOLDINGS LLC,Seller Loan\n"
                                 "99999999,04/02/2025,300000,A,B,Cash\n")
    homes = tmp_path / "mh.csv"
    homes.write_text("Account,Situs Address\nM1,5600 N 43rd Ave Lot 1\nM2,5600 N 43RD AVE SPC 2\nM3,1 Elm St\n")
    st = jobs.ingest_assessor_files(conn, {"sales": sales, "mobile_home": homes}, today=date(2026, 12, 8))
    assert st["park_sales"] == 1 and st["seller_carryback"] == 1 and st["parks_with_home_counts"] == 1
    t = conn.execute("select * from transactions where source='assessor_affidavit'").fetchone()
    assert t["financing"] == "seller_carryback" and t["grantor"] == "HANSEN FAMILY TRUST"
    hc = conn.execute("select homes, matched_by from park_home_counts").fetchone()
    assert (hc["homes"], hc["matched_by"]) == (2, "address")
    assert conn.execute("select count(*) n from alerts where kind='loan_change'").fetchone()["n"] == 1
    assert not jobs.assessor_files_due(conn, today=date(2026, 12, 20))
    # Idempotent.
    jobs.ingest_assessor_files(conn, {"sales": sales, "mobile_home": homes}, today=date(2026, 12, 8))
    assert conn.execute("select count(*) n from transactions where source='assessor_affidavit'").fetchone()["n"] == 1
