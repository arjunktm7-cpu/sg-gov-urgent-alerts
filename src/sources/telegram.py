"""Fetcher for verified official Singapore Government Telegram channels."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from ..config import VERIFIED_TELEGRAM_CHANNELS
from ..models import SGT, OfficialItem
from . import http_get_text, strip_html

logger = logging.getLogger(__name__)

# Matches individual Telegram web preview message blocks with post ID, text, and ISO datetime.
_POST_SPLIT_RE = re.compile(r'<div class="tgme_widget_message_wrap[^"]*">', re.IGNORECASE)
_POST_ID_RE = re.compile(r'data-post="([^"]+)"')
_TEXT_RE = re.compile(
    r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
    re.IGNORECASE | re.DOTALL,
)
_DATETIME_RE = re.compile(r'datetime="(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[^"]*)"')


def _parse_telegram_channel(cfg: dict) -> list[OfficialItem]:
    handle = cfg["handle"]
    channel_url = f"https://t.me/s/{handle}"
    page_html = http_get_text(channel_url)

    # Strict authenticity check: require Telegram's official verified checkmark icon.
    if "verified-icon" not in page_html:
        logger.warning("Skipping Telegram channel @%s: missing verified-icon badge", handle)
        return []

    items: list[OfficialItem] = []
    blocks = _POST_SPLIT_RE.split(page_html)[1:]
    for block in blocks[-12:]:
        post_match = _POST_ID_RE.search(block)
        text_match = _TEXT_RE.search(block)
        dt_match = _DATETIME_RE.search(block)
        if not post_match or not text_match or not dt_match:
            continue

        post_ref = post_match.group(1)  # e.g. PUBFloodAlerts/4123
        clean_text = strip_html(text_match.group(1))
        if len(clean_text) < 15:
            continue

        try:
            published_at = datetime.fromisoformat(dt_match.group(1).replace("Z", "+00:00")).astimezone(SGT)
        except ValueError:
            continue

        # Derive concise title from first sentence / bracketed header
        first_line = re.split(r"(?<=[.!?])\s+|\s{2,}", clean_text, maxsplit=1)[0].strip()
        title = first_line[:140]

        post_url = f"https://t.me/{post_ref}"
        items.append(
            OfficialItem(
                source_id=f"tg:{post_ref}",
                agency_acronym=cfg["agency_acronym"],
                agency_full_name=cfg["agency_full_name"],
                source_channel=cfg["channel_label"],
                title=title,
                url=post_url,
                published_at=published_at,
                excerpt=clean_text[:400],
                full_text=clean_text,
                category_hint=cfg.get("default_category", ""),
            )
        )

    return items


def fetch_verified_telegram_sources() -> list[OfficialItem]:
    """Fetch recent posts from all verified official Singapore Government Telegram channels."""
    results: list[OfficialItem] = []
    with ThreadPoolExecutor(max_workers=len(VERIFIED_TELEGRAM_CHANNELS)) as pool:
        futures = {pool.submit(_parse_telegram_channel, cfg): cfg["handle"] for cfg in VERIFIED_TELEGRAM_CHANNELS}
        for fut in as_completed(futures):
            handle = futures[fut]
            try:
                results.extend(fut.result())
            except Exception as exc:
                logger.warning("Telegram fetch failed for @%s: %s", handle, exc)
    return results
