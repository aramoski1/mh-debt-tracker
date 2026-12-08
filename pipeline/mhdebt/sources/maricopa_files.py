"""Maricopa Assessor bulk downloads: the sales affidavit roll and the mobile home roll. Free, no account.

Page:    https://mcassessor.maricopa.gov/page/data_sales/  (each file is a ZIP linked from this page)
         "Sales Affidavits": parcel number, grantor, grantee, sale date and sale price for sales recorded with
         the County Recorder. Arizona's Affidavit of Property Value (A.R.S. 11-1133, DOR form 82162) also asks
         how the purchase was financed (cash, exchange, assumption, new loan, seller loan / carryback). Whether
         the download carries that answer was not checked: this sandbox could not reach the site on 2026-12-08.
         "Notice of Value - Mobile Home": mobile homes assessed for an annual valuation notice.

The link URLs and the column names were not visible from here. So:
  * the link is found by its label on the page, not hardcoded;
  * columns are matched by name with tabular.resolve_columns, and a file that lacks the required columns
    loads nothing and says which ones it lacked. Run `mhdebt probe assessor-files` to print the real headers.
"""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Iterator

from lxml import html as lhtml

from ..normalize import clean, norm_address, parse_date, parse_money
from . import tabular

PAGE = "https://mcassessor.maricopa.gov/page/data_sales/"
LABELS = {"sales": re.compile(r"SALES AFFIDAVIT"), "mobile_home": re.compile(r"MOBILE HOME")}

SALES_ALIASES: dict[str, list[str]] = {
    "apn": ["APN", "Parcel Number", "ParcelNumber", "Parcel", "Parcel ID"],
    "sale_date": ["Sale Date", "SaleDate", "Sales Date", "Recording Date", "Deed Date", "Date of Sale"],
    "price": ["Sale Price", "SalePrice", "Sales Price", "Price", "Consideration"],
    "grantor": ["Grantor", "Seller", "Seller Name", "Grantor Name"],
    "grantee": ["Grantee", "Buyer", "Buyer Name", "Grantee Name"],
    "financing": ["Method of Financing", "Financing", "Finance Type", "Financing Type", "Finance"],
    "recording_number": ["Recording Number", "Document Number", "Deed Number", "Affidavit Number", "Docket"],
}
MOBILE_ALIASES: dict[str, list[str]] = {
    # The land parcel a home sits on. A home's own account number is not a land parcel, so it is tried last.
    "apn": ["Land Parcel", "Located On Parcel", "Real Property Parcel", "Site Parcel", "APN", "Parcel Number",
            "Parcel"],
    "situs": ["Situs Address", "Situs", "Property Address", "Location Address", "Address"],
}
LOT = re.compile(r"\b(LOT|SPACE|SPC|SP|UNIT|STE|TRLR|#)\b.*$")


def download_links(page_html: bytes | str, base: str = PAGE) -> dict[str, str]:
    """{'sales': url, 'mobile_home': url} found by the anchor text on the data page."""
    from urllib.parse import urljoin

    root = lhtml.fromstring(page_html)
    out: dict[str, str] = {}
    for a in root.iter("a"):
        text = clean(a.text_content())
        href = a.get("href")
        if not href:
            continue
        for kind, pat in LABELS.items():
            if kind not in out and pat.search(text):
                out[kind] = urljoin(base, href)
    return out


def zip_members(path: Path) -> Iterator[Path]:
    """Extract the text files of a ZIP next to it and yield their paths (a plain CSV passes through)."""
    if not zipfile.is_zipfile(path):
        yield path
        return
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            if name.lower().endswith((".csv", ".txt", ".tsv")):
                dest = path.parent / f"{path.stem}__{Path(name).name}"
                dest.write_bytes(zf.read(name))
                yield dest


def apn_key(v) -> str:
    """'145-10-001' and '14510001' compare equal."""
    return re.sub(r"[^0-9A-Z]", "", str(v or "").upper())


def site_address(v) -> str:
    """'4400 E Main St Lot 12' -> '4400 E MAIN ST': the park's street address without the lot."""
    return norm_address(LOT.sub("", clean(v))).strip()


def financing_kind(v) -> str | None:
    """Normalize the affidavit's financing answer. None when the file has no answer."""
    s = clean(v)
    if not s:
        return None
    if re.search(r"SELLER|CARRY|OWNER CARR", s):
        return "seller_carryback"
    if re.search(r"ASSUM", s):
        return "assumption"
    if re.search(r"NEW LOAN|CONVENTIONAL|FHA|VA\b|INSTITUTION|BANK", s):
        return "new_loan"
    if re.search(r"EXCHANGE|1031", s):
        return "exchange"
    if re.search(r"CASH", s):
        return "cash"
    return "other"


def read_sales(path: Path, park_apns: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Sales of park parcels. Returns (rows, missing required columns)."""
    rows, missing = [], []
    for member in zip_members(path):
        headers = _headers(member)
        cols = tabular.resolve_columns(headers, SALES_ALIASES)
        need = [f for f in ("apn", "sale_date", "price") if f not in cols]
        if need:
            missing += [f"{member.name}: {f}" for f in need]
            continue
        for r in tabular.read_rows(member, SALES_ALIASES):
            k = apn_key(r["apn"])
            if k not in park_apns:
                continue
            price = parse_money(r["price"])
            when = parse_date(r["sale_date"])
            if not price or not when:
                continue
            rows.append({"apn": park_apns[k], "sale_date": when, "price": price,
                         "grantor": (r["grantor"] or "").strip() or None,
                         "grantee": (r["grantee"] or "").strip() or None,
                         "financing": financing_kind(r["financing"]),
                         "recording_number": (str(r["recording_number"] or "").strip() or None)})
    return rows, missing


def count_homes(path: Path, park_apns: dict[str, str], park_sites: dict[str, str]) -> tuple[dict[str, tuple[int, str]], list[str]]:
    """Homes per park id: by land parcel when the file has one that matches, else by the street address.

    park_apns maps apn_key -> park_id; park_sites maps site_address -> park_id (only addresses that belong
    to exactly one park). Returns ({park_id: (homes, matched_by)}, missing columns)."""
    counts: dict[str, list] = {}
    missing = []
    for member in zip_members(path):
        cols = tabular.resolve_columns(_headers(member), MOBILE_ALIASES)
        if not cols:
            missing.append(f"{member.name}: apn or situs")
            continue
        for r in tabular.read_rows(member, MOBILE_ALIASES):
            pid, how = park_apns.get(apn_key(r["apn"])), "parcel"
            if not pid and r["situs"]:
                pid, how = park_sites.get(site_address(r["situs"])), "address"
            if pid:
                c = counts.setdefault(pid, [0, how])
                c[0] += 1
                if how == "parcel":
                    c[1] = "parcel"
    return {k: (v[0], v[1]) for k, v in counts.items()}, missing


def _headers(path: Path) -> list[str]:
    import csv

    raw = path.read_bytes()[:20000]
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text, delimiters=",|\t;")
    except csv.Error:
        dialect = csv.excel
    return next(csv.reader(io.StringIO(text), dialect), [])

