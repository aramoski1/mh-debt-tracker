"""Older CMBS deals from the 10-D trustee statement. The fixtures are hand-built in the published layouts."""
from datetime import date
from pathlib import Path

from mhdebt.sources import edgar_10d
from mhdebt.sources.edgar_cmbs import parse_form_index

FIX = Path(__file__).parent / "fixtures"


def test_statement_keeps_park_loans_with_status_and_comment():
    loans = edgar_10d.parse_statement((FIX / "ten_d_ex991_sample.htm").read_bytes(), "1595726",
                                      "COMM 2014-CCRE15 Mortgage Trust", ["AZ"], period=date(2026, 11, 17))
    assert len(loans) == 1
    ln = loans[0]
    assert (ln.pros_id, ln.loan_id, ln.city, ln.state, ln.type_code) == ("14", "30306511", "Mesa", "AZ", "MH")
    assert ln.maturity == date(2027, 2, 6) and ln.rate == 4.81 and ln.balance == 11_900_396.09
    assert ln.flags == {"delinquent", "specially_serviced"} and ln.payment_status == "special servicing"
    assert "maturity extension" in ln.comment


def test_statement_all_states():
    loans = edgar_10d.parse_statement((FIX / "ten_d_ex991_sample.htm").read_bytes(), "1", "T", None)
    assert sorted(ln.state for ln in loans) == ["AZ", "TX"]


def test_annex_names_the_loan_only_when_city_agrees():
    loans = edgar_10d.parse_statement((FIX / "ten_d_ex991_sample.htm").read_bytes(), "1", "T", None)
    annex = edgar_10d.annex_properties((FIX / "prospectus_annex_sample.htm").read_bytes())
    assert annex["14"]["units"] == 212
    assert edgar_10d.apply_annex(loans, annex) == 1  # Dallas loan 22 is Houston in the annex: left unnamed
    by_state = {ln.state: ln for ln in loans}
    assert by_state["AZ"].name == "Sunny Acres Manufactured Housing Community"
    assert by_state["AZ"].address == "4400 East Main Street" and by_state["AZ"].units == 212
    assert by_state["TX"].name is None


def test_trust_query_and_hits():
    assert edgar_10d.trust_queries("COMM 2014-CCRE15 Mortgage Trust") == ['"COMM 2014-CCRE15 Mortgage Trust"',
                                                                        '"2014-CCRE15"']
    payload = {"hits": {"hits": [{"_id": "0001193125-14-123456:d123.htm",
                                  "_source": {"adsh": "0001193125-14-123456", "ciks": ["0001013611"]}}]}}
    assert edgar_10d.prospectus_hits(payload) == [
        "https://www.sec.gov/Archives/edgar/data/1013611/000119312514123456/d123.htm"]


def test_form_index_reads_10d_and_cmbs_names():
    text = ("10-D             COMM 2014-CCRE15 Mortgage Trust                               1595726     2026-11-25  "
            "edgar/data/1595726/0001888524-26-012151.txt\n"
            "10-D             Toyota Auto Receivables 2024-A Owner Trust                    1999999     2026-11-25  "
            "edgar/data/1999999/0001999999-26-000001.txt\n")
    rows = list(parse_form_index(text, form="10-D"))
    assert [r.cik for r in rows] == ["1595726", "1999999"]
    assert edgar_10d.CMBS_NAME.search(rows[0].company.upper())
    assert not edgar_10d.CMBS_NAME.search(rows[1].company.upper())


class _Resp:
    def __init__(self, body):
        self._body = body

    @property
    def text(self):
        return self._body if isinstance(self._body, str) else self._body.decode()

    @property
    def content(self):
        return self._body.encode() if isinstance(self._body, str) else self._body

    def json(self):
        return self._body


class FakeClient:
    """Answers the handful of SEC URLs the job asks for, from fixtures. No network."""

    def __init__(self, statement: bytes, annex: bytes):
        self.statement, self.annex, self.calls = statement, annex, []

    def get(self, url, params=None, **_):
        self.calls.append(url)
        if url.endswith("form.idx"):
            return _Resp("10-D             COMM 2014-CCRE15 Mortgage Trust                    1595726     2026-11-25  "
                         "edgar/data/1595726/0001888524-26-012151.txt\n")
        if url.endswith("index.json"):
            return _Resp({"directory": {"item": [{"name": "ccc14c15_ex991-202611.htm"}, {"name": "x.txt"}]}})
        if url.endswith("ex991-202611.htm"):
            return _Resp(self.statement)
        if "efts" in url:
            return _Resp({"hits": {"hits": [{"_id": "0001193125-14-123456:d123.htm",
                                             "_source": {"adsh": "0001193125-14-123456", "ciks": ["1013611"]}}]}})
        if url.endswith("d123.htm"):
            return _Resp(self.annex)
        raise AssertionError(url)


def test_ingest_cmbs_10d(conn):
    from mhdebt import jobs

    client = FakeClient((FIX / "ten_d_ex991_sample.htm").read_bytes(), (FIX / "prospectus_annex_sample.htm").read_bytes())
    st = jobs.ingest_cmbs_10d(conn, client, ["AZ"], today=date(2026, 12, 1))
    assert st["park_loans"] == 1 and st["named_from_prospectus"] == 1 and st["prospectus_lookups"] == 1
    row = conn.execute("select * from loans where source='cmbs'").fetchone()
    assert row["source_loan_id"] == "1595726:10d:14"
    assert row["property_name_raw"] == "Sunny Acres Manufactured Housing Community"
    assert row["maturity_basis"] == "reported" and row["payment_status"] == "special servicing"
    assert row["raw"]["servicer_comment"].startswith("Borrower requested")
    # Same filing again: skipped, nothing duplicated, no second prospectus search.
    n = len(client.calls)
    jobs.ingest_cmbs_10d(conn, client, ["AZ"], today=date(2026, 12, 1))
    assert conn.execute("select count(*) n from loans").fetchone()["n"] == 1
    assert not any("efts" in u for u in client.calls[n:])
