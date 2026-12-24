"""Official Singapore government source fetchers."""

from __future__ import annotations

import html
import logging
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Callable, Optional

from ..config import HTTP_TIMEOUT_SECONDS, HTTP_USER_AGENT
from ..models import SGT, OfficialItem

logger = logging.getLogger(__name__)


def http_get_text(url: str, timeout: int = HTTP_TIMEOUT_SECONDS) -> str:
    """Fetch URL with standard browser User-Agent and UTF-8 decoding."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": HTTP_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-SG,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def strip_html(raw: str) -> str:
    """Convert HTML fragment to clean, normalized plain text."""
    text = re.sub(r"<br\s*/?>", " ", raw, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_human_date_sgt(text: str) -> Optional[datetime]:
    """Parse common Singapore government date formats (e.g. '24 December 2026', '24 Dec 2026')."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    for fmt in (
        "%d %B %Y",
        "%d %b %Y",
        "%d %B %Y %I:%M %p",
        "%d %b %Y %I:%M %p",
        "%d %B %Y, %H:%M",
        "%d %b %Y, %H:%M",
        "%Y-%m-%d",
        "%Y%m%d",
    ):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.replace(tzinfo=SGT)
        except ValueError:
            continue
    return None


def fetch_all_sources() -> tuple[list[OfficialItem], list[str]]:
    """Run all verified official fetchers concurrently. Returns (items, warnings)."""
    from .agency_html import fetch_agency_html_sources
    from .data_gov_sg import fetch_data_gov_sg_alerts
    from .gov_rss import fetch_gov_rss_sources
    from .isomer import fetch_isomer_sources
    from .telegram import fetch_verified_telegram_sources

    fetchers: list[tuple[str, Callable[[], list[OfficialItem]]]] = [
        ("telegram", fetch_verified_telegram_sources),
        ("data_gov_sg", fetch_data_gov_sg_alerts),
        ("isomer", fetch_isomer_sources),
        ("agency_html", fetch_agency_html_sources),
        ("gov_rss", fetch_gov_rss_sources),
    ]

    all_items: list[OfficialItem] = []
    warnings: list[str] = []

    with ThreadPoolExecutor(max_workers=len(fetchers)) as pool:
        future_map = {pool.submit(fn): name for name, fn in fetchers}
        for fut in as_completed(future_map):
            name = future_map[fut]
            try:
                items = fut.result()
                logger.info("Source group '%s' fetched %d items", name, len(items))
                all_items.extend(items)
            except Exception as exc:
                msg = f"Source group '{name}' failed: {exc}"
                logger.warning(msg)
                warnings.append(msg)

    return all_items, warnings
