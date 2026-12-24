"""Islandwide *.gov.sg discovery via Google News SG RSS, strictly enforcing .gov.sg source domains."""

from __future__ import annotations

import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from email.utils import parsedate_to_datetime

from ..config import GOV_DOMAIN_AGENCY_MAP, GOV_RSS_QUERIES
from ..models import SGT, OfficialItem
from . import http_get_text, strip_html

logger = logging.getLogger(__name__)


def _lookup_gov_agency(source_url: str) -> tuple[str, str, str] | None:
    """Strictly verify that source_url belongs to an official *.gov.sg domain."""
    if not source_url:
        return None
    parsed = urllib.parse.urlparse(source_url.strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if not (host == "gov.sg" or host.endswith(".gov.sg")):
        return None

    # Exact or parent domain lookup in our registry.
    parts = host.split(".")
    for i in range(len(parts) - 2):
        candidate = ".".join(parts[i:])
        if candidate in GOV_DOMAIN_AGENCY_MAP:
            acronym, full_name = GOV_DOMAIN_AGENCY_MAP[candidate]
            return acronym, full_name, host

    # Any other valid *.gov.sg ministry / statutory board domain.
    sub = host.removesuffix(".gov.sg").split(".")[-1].upper()
    return sub or "Gov.sg", f"Singapore Government ({host})", host


def _fetch_single_rss(query_name: str, query: str) -> list[OfficialItem]:
    encoded = urllib.parse.quote_plus(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=en-SG&gl=SG&ceid=SG:en"
    xml_text = http_get_text(url)
    root = ET.fromstring(xml_text)

    items: list[OfficialItem] = []
    for item_el in root.findall(".//item")[:40]:
        source_el = item_el.find("source")
        source_url = source_el.attrib.get("url", "") if source_el is not None else ""
        agency = _lookup_gov_agency(source_url)
        if not agency:
            # Strict gate: reject anything whose publisher domain is not *.gov.sg.
            continue

        acronym, full_name, host = agency
        raw_title = (item_el.findtext("title") or "").strip()
        # Strip trailing " - Agency Name" suffix added by Google News RSS.
        title = re.sub(r"\s+-\s+[^-]{2,80}$", "", raw_title).strip()
        if len(title) < 10:
            continue

        pub_raw = item_el.findtext("pubDate") or ""
        try:
            published_at = parsedate_to_datetime(pub_raw).astimezone(SGT)
        except Exception:
            continue

        link = (item_el.findtext("link") or source_url).strip()
        desc = strip_html(item_el.findtext("description") or "")
        excerpt = desc[:350] if len(desc) > len(title) + 15 else title

        items.append(
            OfficialItem(
                source_id=f"govrss:{host}:{title.lower()[:80]}",
                agency_acronym=acronym,
                agency_full_name=full_name,
                source_channel=f"Official Website ({host})",
                title=title,
                url=link if ".gov.sg" in link else source_url,
                published_at=published_at,
                excerpt=excerpt,
                full_text=f"{title}. {excerpt}",
            )
        )

    return items


def fetch_gov_rss_sources() -> list[OfficialItem]:
    """Discover recent official updates across all *.gov.sg ministries and statutory boards."""
    results: list[OfficialItem] = []
    with ThreadPoolExecutor(max_workers=len(GOV_RSS_QUERIES)) as pool:
        futures = {pool.submit(_fetch_single_rss, name, q): name for name, q in GOV_RSS_QUERIES}
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                results.extend(fut.result())
            except Exception as exc:
                logger.warning("Gov RSS query '%s' failed: %s", name, exc)
    return results
