"""Older CMBS deals from the monthly 10-D trustee statement (exhibit EX-99.1), named from the deal's prospectus.

Why: the ABS-EE loan tape (edgar_cmbs.py) exists only for deals issued after Regulation AB II took effect in
November 2016. Deals from 2012 to 2016 carry the 10-year loans maturing now, and they report only through the
10-D statement. The same statement also lists delinquent, specially serviced and modified loans for every deal.

Discovery:  https://www.sec.gov/Archives/edgar/full-index/{year}/QTR{q}/form.idx  (form type "10-D")
            Trusts that also file ABS-EE are skipped: their loans already come from the EX-102 tape.
Statement:  https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dashes}/index.json -> the EX-99.1 .htm
            Trustee layouts differ. A Computershare statement (checked 2026-12-08 on COMM 2014-CCRE15) has a
            "Mortgage Loan Detail (Part 1)" table with Pros ID, Loan ID, Property Type, City, State, Interest
            Accrual Type, Gross Rate, ..., Original Maturity Date, Adjusted Maturity Date, Beginning and Ending
            Scheduled Balance, Paid Through Date. It has no property name. Other sections: Delinquency Loan
            Detail, Specially Serviced Loan Detail (Parts 1 and 2), Modified Loan Detail.
            Tables are read by header words, not by position, so another trustee's layout can still parse.
Prospectus: https://efts.sec.gov/LATEST/search-index?q="{trust name}"&forms=424B5,424B2,424B3
            Annex A-1 lists every loan at issue with its loan number, property name, address and units. The
            loan number there is the statement's Pros ID. Only trusts with a park loan are looked up.

Property type code MH is manufactured housing. RV parks have no code; when a statement or annex gives a
property name, OT/LO/MU/98 rows with park words in the name are kept too (same rule as edgar_cmbs).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable

from lxml import html as lhtml

from ..http import PoliteClient
from ..normalize import clean, parse_date, parse_money, parse_pct
from .edgar_cmbs import ARCHIVES, NON_CMBS, RV_NAME, AbsFiling, parse_form_index, quarters_back

EFTS_URL = "https://efts.sec.gov/LATEST/search-index"
PARK_TYPES = {"MH"}
MAYBE_PARK_TYPES = {"OT", "LO", "MU", "98"}
PARK_TYPE_WORDS = re.compile(r"MOBILE HOME|MANUFACTURED")
# 10-D filers whose names look like CMBS trusts. Auto, card and RMBS shelves are dropped by NON_CMBS first.
CMBS_NAME = re.compile(r"COMMERCIAL MORTGAGE|MORTGAGE TRUST|MORTGAGE SECURITIES|CMBS|COMMERCIAL SECURITIES|"
                       r"\b\d{4}-C\d|\b\d{4}-[A-Z]*C[A-Z]*\d")
US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM "
                "NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split())

# Header words for each field. The first pattern that matches a column wins, so the more specific come first.
COLUMNS: dict[str, tuple[str, ...]] = {
    # Labels are compared after clean(), which drops punctuation: "Loan #" reads as "LOAN".
    "pros_id": (r"PROS\w* ID", r"PROSPECTUS (LOAN )?ID", r"^LOAN( NO)?$", r"MORTGAGE LOAN NUMBER", r"LOAN SEQ"),
    "loan_id": (r"^LOAN ID", r"^ODCR", r"LOAN NUMBER", r"CONTROL"),
    "name": (r"PROPERTY NAME", r"^NAME$", r"MORTGAGED PROPERTY$"),
    "address": (r"^ADDRESS", r"STREET ADDRESS", r"PROPERTY ADDRESS"),
    "type": (r"PROP\w* TYPE", r"^TYPE$", r"GENERAL PROPERTY TYPE"),
    "city": (r"^CITY",),
    "state": (r"^STATE",),
    "zip": (r"^ZIP",),
    "units": (r"UNITS", r"PADS", r"SITES", r"ROOMS"),
    "rate": (r"GROSS (RATE|COUPON)", r"NOTE RATE", r"MORTGAGE RATE", r"INTEREST RATE", r"^RATE$"),
    "maturity_adjusted": (r"ADJUSTED MATURITY",),
    "maturity": (r"ORIG\w* MATURITY", r"^MATURITY( DATE)?$", r"MATURITY DATE"),
    "ard": (r"ANTICIPATED REPAY", r"^ARD"),
    "balance": (r"ENDING SCHEDULED BALANCE", r"ENDING (PRINCIPAL )?BALANCE", r"CURRENT BALANCE",
                r"CUT.?OFF DATE (PRINCIPAL )?BALANCE", r"SCHEDULED BALANCE"),
    "original_balance": (r"ORIGINAL (PRINCIPAL )?BALANCE",),
    "paid_through": (r"PAID THROUGH",),
    "comment": (r"COMMENT",),
}
SECTIONS = (
    ("specially_serviced", re.compile(r"SPECIALLY SERVICED")),
    ("delinquent", re.compile(r"DELINQUEN")),
    ("modified", re.compile(r"MODIFIED LOAN")),
    ("loan_detail", re.compile(r"MORTGAGE LOAN DETAIL|LOAN LEVEL DETAIL|COLLATERAL DETAIL|ANNEX A")),
)


@dataclass
class StatementLoan:
    trust_cik: str
    trust_name: str
    pros_id: str | None
    loan_id: str | None
    type_code: str | None
    city: str | None
    state: str | None
    name: str | None = None
    address: str | None = None
    zip: str | None = None
    units: int | None = None
    rate: float | None = None
    maturity: date | None = None
    ard: date | None = None
    balance: float | None = None
    paid_through: date | None = None
    flags: set[str] = field(default_factory=set)
    comment: str | None = None
    period: date | None = None

    @property
    def key(self) -> str:
        return self.pros_id or self.loan_id or ""

    @property
    def payment_status(self) -> str | None:
        if "specially_serviced" in self.flags:
            return "special servicing"
        if "delinquent" in self.flags:
            return "delinquent"
        return "0"  # the CMBS code for current, so a cured loan does not keep last month's status


# ---------------------------------------------------------------------------
# Generic table reading
# ---------------------------------------------------------------------------

def _cell_text(el) -> str:
    if not isinstance(el.tag, str):  # comments and processing instructions
        return ""
    return re.sub(r"\s+", " ", el.text_content() or "").strip()


def table_rows(table) -> list[list[str]]:
    """Rows of cell text with colspans expanded, so a header cell lines up with the data under it."""
    out = []
    for tr in table.iter("tr"):
        row: list[str] = []
        for td in tr:
            if td.tag not in ("td", "th"):
                continue
            span = td.get("colspan")
            n = int(span) if span and span.isdigit() else 1
            row.extend([_cell_text(td)] + [""] * (n - 1))
        if any(row):
            out.append(row)
    return out


def _id_like(c: str) -> bool:
    return bool(re.fullmatch(r"[A-Z0-9][A-Z0-9\-\.]{0,14}", c) and re.search(r"\d", c))


def _is_data_row(row: list[str]) -> bool:
    """A loan row: it starts with a loan number, and has a two-letter state or a second loan number beside it."""
    if not row or not _id_like(row[0]):
        return False
    return any(c in US_STATES for c in row) or (len(row) > 1 and _id_like(row[1]))


def map_columns(rows: list[list[str]]) -> tuple[dict[str, int], int] | None:
    """Find the header block and return (field -> column index, first data row). None if not a loan table."""
    first_data = next((i for i, r in enumerate(rows[:15]) if _is_data_row(r)), None)
    if first_data is None or first_data == 0:
        return None
    width = max(len(r) for r in rows[:first_data])
    labels = []
    for col in range(width):
        parts = [rows[r][col] for r in range(first_data) if col < len(rows[r]) and rows[r][col]]
        labels.append(clean(" ".join(parts)))
    found: dict[str, int] = {}
    for fld, pats in COLUMNS.items():
        for pat in pats:
            hit = next((i for i, lab in enumerate(labels) if lab and re.search(pat, lab) and i not in found.values()),
                       None)
            if hit is not None:
                found[fld] = hit
                break
    if not ({"pros_id", "loan_id"} & found.keys()):
        return None
    return found, first_data


def _section(table, rows: list[list[str]]) -> str | None:
    """Which statement section a table belongs to, from its own first rows or the text just before it."""
    context = " ".join(" ".join(r) for r in rows[:3])
    prev = table.getprevious()
    hops = 0
    while prev is not None and hops < 4:
        context = _cell_text(prev) + " " + context
        prev = prev.getprevious()
        hops += 1
    up = clean(context)
    for name, pat in SECTIONS:
        if pat.search(up):
            return name
    return None


def read_tables(doc_html: bytes | str) -> list[tuple[str | None, dict[str, int], list[list[str]]]]:
    """Every loan table in the document as (section, columns, data rows)."""
    root = lhtml.fromstring(doc_html)
    out = []
    for table in root.iter("table"):
        rows = table_rows(table)
        if len(rows) < 2:
            continue
        mapped = map_columns(rows)
        if not mapped:
            continue
        cols, start = mapped
        data = [r for r in rows[start:] if _is_data_row(r)]
        if data:
            out.append((_section(table, rows), cols, data))
    return out


def _get(row: list[str], cols: dict[str, int], fld: str) -> str | None:
    i = cols.get(fld)
    if i is None or i >= len(row):
        return None
    v = row[i].strip()
    return v or None


def _is_park(type_code: str | None, name: str | None) -> bool:
    t = clean(type_code)
    if t in PARK_TYPES or PARK_TYPE_WORDS.search(t):
        return True
    return t in MAYBE_PARK_TYPES and bool(name) and bool(RV_NAME.search(clean(name)))


# ---------------------------------------------------------------------------
# Statement
# ---------------------------------------------------------------------------

def parse_statement(doc_html: bytes | str, cik: str, trust: str, states: Iterable[str] | None,
                    period: date | None = None) -> list[StatementLoan]:
    """Park loans in one trustee statement, with status flags from the delinquency and special servicing tables."""
    tables = read_tables(doc_html)
    loans: dict[str, StatementLoan] = {}
    flagged: dict[str, set[str]] = {}
    comments: dict[str, str] = {}
    for section, cols, data in tables:
        for row in data:
            pid, lid = _get(row, cols, "pros_id"), _get(row, cols, "loan_id")
            keys = [k for k in (pid, lid) if k]
            if section in ("specially_serviced", "delinquent", "modified"):
                for k in keys:
                    flagged.setdefault(k, set()).add(section)
                    c = _get(row, cols, "comment")
                    if c:
                        comments[k] = c
            if "type" not in cols:
                continue
            name = _get(row, cols, "name")
            if not _is_park(_get(row, cols, "type"), name):
                continue
            key = pid or lid
            ln = loans.get(key) or StatementLoan(
                trust_cik=cik, trust_name=trust, pros_id=pid, loan_id=lid,
                type_code=clean(_get(row, cols, "type")) or None, city=_get(row, cols, "city"),
                state=clean(_get(row, cols, "state")) or None, period=period)
            ln.name = ln.name or name
            ln.address = ln.address or _get(row, cols, "address")
            ln.rate = ln.rate or parse_pct(_get(row, cols, "rate"))
            ln.maturity = (ln.maturity or parse_date(_get(row, cols, "maturity_adjusted"))
                           or parse_date(_get(row, cols, "maturity")))
            ln.ard = ln.ard or parse_date(_get(row, cols, "ard"))
            ln.balance = ln.balance or parse_money(_get(row, cols, "balance"))
            ln.paid_through = ln.paid_through or parse_date(_get(row, cols, "paid_through"))
            loans[key] = ln
    keep = {s.upper() for s in states} if states else None
    out = []
    for ln in loans.values():
        if keep and ln.state not in keep:
            continue
        for k in (ln.pros_id, ln.loan_id):
            if k and k in flagged:
                ln.flags |= flagged[k]
            if k and k in comments:
                ln.comment = comments[k]
        out.append(ln)
    return out


def legacy_10d_filings(client: PoliteClient, today: date | None = None, quarters: int = 2,
                       skip_ciks: set[str] | None = None) -> list[AbsFiling]:
    """Latest 10-D per CMBS-looking trust that does not also file ABS-EE."""
    today = today or date.today()
    latest: dict[str, AbsFiling] = {}
    abs_ee: set[str] = set(skip_ciks or ())
    for year, q in quarters_back(today, quarters):
        url = f"{ARCHIVES}/edgar/full-index/{year}/QTR{q}/form.idx"
        try:
            text = client.get(url, cache_ttl=6 * 3600).text
        except Exception:  # noqa: BLE001 - a future quarter may not exist yet
            continue
        abs_ee |= {f.cik for f in parse_form_index(text)}
        for f in parse_form_index(text, form="10-D"):
            name = f.company.upper()
            if NON_CMBS.search(name) or not CMBS_NAME.search(name):
                continue
            if f.cik not in latest or f.filed > latest[f.cik].filed:
                latest[f.cik] = f
    return sorted((f for c, f in latest.items() if c not in abs_ee), key=lambda f: f.company)


def find_statement_url(client: PoliteClient, filing: AbsFiling) -> str | None:
    idx = client.get(f"{filing.folder}/index.json", cache_ttl=30 * 86400).json()
    names = [i["name"] for i in idx.get("directory", {}).get("item", [])]
    pages = [n for n in names if n.lower().endswith((".htm", ".html"))]
    for pat in (r"ex[-_]?99[-_.]?1\b|ex[-_]?991|ex99[-_]?1", r"ex[-_]?99", r"99[-_.]?1"):
        for n in pages:
            if re.search(pat, n.lower()):
                return f"{filing.folder}/{n}"
    return None


def fetch_statement(client: PoliteClient, filing: AbsFiling, states: Iterable[str] | None) -> list[StatementLoan] | None:
    url = find_statement_url(client, filing)
    if not url:
        return None
    body = client.get(url, cache_ttl=30 * 86400).content
    return parse_statement(body, filing.cik, filing.company, states, period=filing.filed)


# ---------------------------------------------------------------------------
# Prospectus annex: names and addresses for the statement's loan numbers
# ---------------------------------------------------------------------------

def trust_queries(trust: str) -> list[str]:
    """Phrases to find the deal's prospectus: the full trust name first, then the deal id ('2014-CCRE15').
    The id alone can match another shelf's deal with the same number; apply_annex's city check guards that."""
    out = [f'"{trust.strip()}"']
    m = re.search(r"\b(\d{4}-[A-Z0-9]+)\b", trust.upper())
    if m:
        out.append(f'"{m.group(1)}"')
    return out


def prospectus_hits(payload: dict) -> list[str]:
    """Document URLs from an EDGAR full-text search answer, main documents first."""
    out = []
    for hit in ((payload.get("hits") or {}).get("hits")) or []:
        src = hit.get("_source") or {}
        adsh, ciks = src.get("adsh"), src.get("ciks") or []
        fname = (hit.get("_id") or "").split(":", 1)[-1]
        if not (adsh and ciks and fname):
            continue
        out.append(f"{ARCHIVES}/edgar/data/{int(ciks[0])}/{adsh.replace('-', '')}/{fname}")
    return out


def annex_properties(doc_html: bytes | str) -> dict[str, dict]:
    """Loan number -> name, address, city, state, units, from any annex table that has a property name column."""
    out: dict[str, dict] = {}
    for _section_name, cols, data in read_tables(doc_html):
        if "name" not in cols:
            continue
        for row in data:
            k = _get(row, cols, "pros_id") or _get(row, cols, "loan_id")
            if not k:
                continue
            k = k.lstrip("0") or k
            rec = out.setdefault(k, {})
            for fld in ("name", "address", "city", "state", "zip", "type"):
                rec.setdefault(fld, _get(row, cols, fld))
            if rec.get("units") is None:
                u = parse_money(_get(row, cols, "units"))
                rec["units"] = int(u) if u else None
    return out


def apply_annex(loans: list[StatementLoan], annex: dict[str, dict]) -> int:
    """Fill names from the annex when the loan number and city agree. Returns how many were filled."""
    n = 0
    for ln in loans:
        a = annex.get((ln.pros_id or "").lstrip("0"))
        if not a or not a.get("name"):
            continue
        if ln.city and a.get("city") and clean(ln.city) != clean(a["city"]):
            continue  # the annex numbers a different loan; do not guess
        ln.name, ln.address = ln.name or a["name"], ln.address or a.get("address")
        ln.zip, ln.units = ln.zip or a.get("zip"), ln.units or a.get("units")
        n += 1
    return n
