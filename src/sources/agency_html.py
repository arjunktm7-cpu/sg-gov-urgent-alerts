"""Direct HTML parsers for non-Isomer official Singapore government newsrooms (SPF, MOM, PUB)."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from ..models import SGT, OfficialItem
from . import http_get_text, parse_human_date_sgt, strip_html

logger = logging.getLogger(__name__)


def _fetch_spf_news() -> list[OfficialItem]:
    """Parse Singapore Police Force Media Hub news listing (police.gov.sg)."""
    base = "https://www.police.gov.sg"
    html_text = http_get_text(f"{base}/media-hub/news")
    # SPF URLs embed YYYYMMDD date prefix: /media-hub/news/2026/12/20261224_slug
    pattern = re.compile(
        r'href="(/media-hub/news/(20\d{2})/(\d{2})/(20\d{6})_[^"]+)"',
        re.IGNORECASE,
    )
    seen: set[str] = set()
    items: list[OfficialItem] = []

    for m in pattern.finditer(html_text):
        href, _, _, yyyymmdd = m.group(1), m.group(2), m.group(3), m.group(4)
        url = f"{base}{href}"
        if url in seen:
            continue
        seen.add(url)

        published_at = parse_human_date_sgt(yyyymmdd)
        if not published_at:
            continue

        # Extract nearby title from anchor/card context or fall back to readable slug.
        window = html_text[m.start() : m.start() + 700]
        h_match = re.search(r"<h[2-5][^>]*>(.*?)</h[2-5]>", window, re.IGNORECASE | re.DOTALL)
        if h_match:
            title = strip_html(h_match.group(1))
        else:
            slug = href.rsplit("/", 1)[-1]
            slug = re.sub(r"^20\d{6}_", "", slug)
            title = re.sub(r"[_-]+", " ", slug).strip().title()

        if len(title) < 8:
            continue

        items.append(
            OfficialItem(
                source_id=f"spf:{href}",
                agency_acronym="SPF",
                agency_full_name="Singapore Police Force",
                source_channel="SPF Media Hub (police.gov.sg)",
                title=title,
                url=url,
                published_at=published_at,
                excerpt=title,
                full_text=title,
                category_hint="Safety",
            )
        )
        if len(items) >= 15:
            break

    return items


def _fetch_mom_news() -> list[OfficialItem]:
    """Parse Ministry of Manpower press releases (mom.gov.sg)."""
    base = "https://www.mom.gov.sg"
    html_text = http_get_text(f"{base}/newsroom/press-releases")
    pattern = re.compile(
        r'href="(/newsroom/press-releases/(20\d{2})/(\d{4})-[^"]+)"[^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    seen: set[str] = set()
    items: list[OfficialItem] = []

    for m in pattern.finditer(html_text):
        href, year, mmdd, inner = m.group(1), m.group(2), m.group(3), m.group(4)
        url = f"{base}{href}"
        if url in seen:
            continue
        title = strip_html(inner)
        if len(title) < 10:
            continue
        try:
            published_at = datetime.strptime(f"{year}{mmdd}", "%Y%m%d").replace(tzinfo=SGT)
        except ValueError:
            continue
        seen.add(url)
        items.append(
            OfficialItem(
                source_id=f"mom:{href}",
                agency_acronym="MOM",
                agency_full_name="Ministry of Manpower",
                source_channel="MOM Press Releases (mom.gov.sg)",
                title=title,
                url=url,
                published_at=published_at,
                excerpt=title,
                full_text=title,
                category_hint="Policy",
            )
        )
        if len(items) >= 12:
            break

    return items


def _fetch_pub_news() -> list[OfficialItem]:
    """Parse PUB Media Releases (pub.gov.sg)."""
    base = "https://www.pub.gov.sg"
    html_text = http_get_text(f"{base}/Resources/News-Room/PressReleases")
    pattern = re.compile(
        r'href="(/Resources/News-Room/PressReleases/(20\d{2})/(\d{2})/[^"]+)"',
        re.IGNORECASE,
    )
    seen: set[str] = set()
    items: list[OfficialItem] = []

    for m in pattern.finditer(html_text):
        href, year, month = m.group(1), m.group(2), m.group(3)
        url = f"{base}{href}"
        if url in seen:
            continue
        seen.add(url)

        window = html_text[max(0, m.start() - 300) : m.start() + 600]
        d_match = re.search(
            r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2})\b",
            strip_html(window),
            re.IGNORECASE,
        )
        published_at = parse_human_date_sgt(d_match.group(1)) if d_match else None
        if not published_at:
            try:
                published_at = datetime(int(year), int(month), 1, tzinfo=SGT)
            except ValueError:
                continue

        slug = href.rsplit("/", 1)[-1]
        title = re.sub(r"[-_]+", " ", slug).strip()
        if len(title) < 8:
            continue

        items.append(
            OfficialItem(
                source_id=f"pub:{href}",
                agency_acronym="PUB",
                agency_full_name="PUB, Singapore's National Water Agency",
                source_channel="PUB Media Releases (pub.gov.sg)",
                title=title,
                url=url,
                published_at=published_at,
                excerpt=title,
                full_text=title,
                category_hint="Utility",
            )
        )
        if len(items) >= 10:
            break

    return items


def fetch_article_excerpt(url: str) -> str:
    """Best-effort fetch of a verified official .gov.sg article to extract a crisp verbatim excerpt."""
    try:
        html_text = http_get_text(url, timeout=8)
    except Exception:
        return ""
    # Prefer meta description or first substantial paragraph.
    meta = re.search(
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']{30,450})["\']',
        html_text,
        re.IGNORECASE,
    )
    if meta:
        return strip_html(meta.group(1))[:360]

    for p_match in re.finditer(r"<p[^>]*>(.*?)</p>", html_text, re.IGNORECASE | re.DOTALL):
        text = strip_html(p_match.group(1))
        if len(text) >= 60 and "gov.sg" not in text.lower()[:40] and "cookie" not in text.lower():
            return text[:360]
    return ""


def fetch_agency_html_sources() -> list[OfficialItem]:
    """Fetch official newsroom items from SPF, MOM, and PUB."""
    results: list[OfficialItem] = []
    tasks = [("SPF", _fetch_spf_news), ("MOM", _fetch_mom_news), ("PUB", _fetch_pub_news)]
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        futures = {pool.submit(fn): name for name, fn in tasks}
        for fut in as_completed(futures):
            name = futures[fut]
            try:
                results.extend(fut.result())
            except Exception as exc:
                logger.warning("Agency HTML fetch failed for %s: %s", name, exc)
    return results
