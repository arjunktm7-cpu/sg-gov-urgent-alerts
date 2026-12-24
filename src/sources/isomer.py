"""Unified parser for official Singapore Government Isomer Next.js advisory & newsroom pages."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..config import ISOMER_SOURCES
from ..models import OfficialItem
from . import http_get_text, parse_human_date_sgt, strip_html

logger = logging.getLogger(__name__)

# Matches Isomer collection listing cards: <a ... href="/prefix/slug">...date...<h2>title</h2>...</a>
_ANCHOR_RE = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_DATE_RE = re.compile(
    r"\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+20\d{2})\b",
    re.IGNORECASE,
)
_HEADING_RE = re.compile(r"<h[23][^>]*>(.*?)</h[23]>", re.IGNORECASE | re.DOTALL)
_PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.IGNORECASE | re.DOTALL)


def _fetch_isomer_page(cfg: dict) -> list[OfficialItem]:
    html_text = http_get_text(cfg["url"])
    prefix = cfg["href_prefix"]
    base_url = cfg["base_url"].rstrip("/")
    seen_urls: set[str] = set()
    items: list[OfficialItem] = []

    for match in _ANCHOR_RE.finditer(html_text):
        href = match.group(1).strip()
        if not href.startswith(prefix) or href.rstrip("/") == prefix.rstrip("/"):
            continue
        full_url = f"{base_url}{href}" if href.startswith("/") else href
        if full_url in seen_urls:
            continue

        inner = match.group(2)
        h_match = _HEADING_RE.search(inner)
        d_match = _DATE_RE.search(strip_html(inner))
        if not h_match or not d_match:
            continue

        title = strip_html(h_match.group(1))
        if len(title) < 8:
            continue

        published_at = parse_human_date_sgt(d_match.group(1))
        if not published_at:
            continue

        # Gather non-date paragraph text as excerpt/summary.
        paras = [strip_html(p) for p in _PARA_RE.findall(inner)]
        summary_parts = [p for p in paras if p and p != d_match.group(1) and len(p) > 20]
        excerpt = " ".join(summary_parts)[:400] if summary_parts else title

        seen_urls.add(full_url)
        items.append(
            OfficialItem(
                source_id=f"isomer:{cfg['name']}:{href}",
                agency_acronym=cfg["agency_acronym"],
                agency_full_name=cfg["agency_full_name"],
                source_channel=cfg["channel_label"],
                title=title,
                url=full_url,
                published_at=published_at,
                excerpt=excerpt,
                full_text=f"{title}. {excerpt}",
                category_hint=cfg.get("default_category", ""),
            )
        )
        if len(items) >= 15:
            break

    return items


def fetch_isomer_sources() -> list[OfficialItem]:
    """Fetch latest listings from all configured official Isomer .gov.sg pages."""
    results: list[OfficialItem] = []
    with ThreadPoolExecutor(max_workers=len(ISOMER_SOURCES)) as pool:
        futures = {pool.submit(_fetch_isomer_page, cfg): cfg["name"] for cfg in ISOMER_SOURCES}
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                results.extend(fut.result())
            except Exception as exc:
                logger.warning("Isomer fetch failed for '%s': %s", name, exc)
    return results
