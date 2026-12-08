"""Headlines on park sales and park loans. Only the title and link are kept; the article page is not fetched.

Google News RSS carries trade press that cannot be read directly (GlobeSt answered with an error and
MHInsider's robots.txt disallows its feed on 2026-12-08). Commercial Observer publishes a plain RSS feed
(checked 2026-12-08: title, link and pubDate on each item); its items are kept only when they mention a park.
"""
from __future__ import annotations

import hashlib
import re
from email.utils import parsedate_to_datetime

from lxml import etree

NEWS_URL = "https://news.google.com/rss/search"
QUERY = 'Arizona "mobile home park"'
# Extra Google News queries: park loan distress anywhere, and Arizona RV parks. Each keeps up to LIMIT items.
LOAN_QUERIES = (
    '"mobile home park" loan (CMBS OR "special servicing" OR foreclosure OR receiver)',
    '"manufactured housing community" (loan OR refinance OR CMBS OR foreclosure)',
    '("RV park" OR "RV resort" OR campground) (loan OR foreclosure OR receiver OR refinance)',
    'Arizona ("RV park" OR "RV resort")',
)
TRADE_FEEDS = (("commercial_observer", "https://commercialobserver.com/feed/"),)
PARK_WORDS = re.compile(r"mobile[- ]home|manufactured[- ]hous|\bMHC\b|\bMHP\b|\bRV (park|resort)|campground|"
                        r"trailer park", re.I)
LIMIT = 15


def parse_rss(xml: bytes, limit: int = LIMIT, source: str = "google_news", park_only: bool = False) -> list[dict]:
    root = etree.fromstring(xml)
    out = []
    for item in root.findall(".//item"):
        if len(out) >= limit:
            break
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not link or not title:
            continue
        if park_only and not PARK_WORDS.search(f"{title} {item.findtext('description') or ''}"):
            continue
        filed = None
        raw_date = item.findtext("pubDate")
        if raw_date:
            try:
                filed = parsedate_to_datetime(raw_date).date().isoformat()
            except (TypeError, ValueError, OverflowError):
                filed = None
        out.append({
            "source": source,
            "source_id": hashlib.sha256(link.encode()).hexdigest()[:24],
            "title": title,
            "url": link,
            "filed_on": filed,
            "form": "rss",
            "snippet": (item.findtext("source") or "").strip() or None,
        })
    return out
