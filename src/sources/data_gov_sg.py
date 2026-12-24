"""Real-time NEA environmental alerts from official data.gov.sg APIs (PSI & PM2.5)."""

from __future__ import annotations

import json
import logging
from datetime import datetime

from ..config import PM25_THRESHOLDS, PSI_THRESHOLDS
from ..models import SGT, OfficialItem, now_sgt
from . import http_get_text

logger = logging.getLogger(__name__)

PSI_URL = "https://api-open.data.gov.sg/v2/real-time/api/psi"
PM25_URL = "https://api-open.data.gov.sg/v2/real-time/api/pm25"


def _parse_iso(ts: str) -> datetime:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(SGT)
    except Exception:
        return now_sgt()


def _check_psi() -> list[OfficialItem]:
    data = json.loads(http_get_text(PSI_URL))
    items_list = data.get("data", {}).get("items", [])
    if not items_list:
        return []
    latest = items_list[0]
    readings = latest.get("readings", {}).get("psi_twenty_four_hourly", {})
    if not readings:
        return []

    regional = {k: int(v) for k, v in readings.items() if k != "national" and isinstance(v, (int, float))}
    if not regional:
        return []

    max_region = max(regional, key=regional.get)
    max_val = regional[max_region]
    matched = None
    for threshold, level, label in PSI_THRESHOLDS:
        if max_val >= threshold:
            matched = (level, label)
            break
    if not matched:
        return []

    level, label = matched
    affected = [f"{r.title()} ({v})" for r, v in sorted(regional.items()) if v >= 101]
    updated_at = _parse_iso(latest.get("updateTimestamp") or latest.get("timestamp", ""))
    day_key = updated_at.strftime("%Y%m%d")
    summary = (
        f"24-hour PSI has reached {label} levels ({max_val} in {max_region.title()} Singapore). "
        f"Affected regions: {', '.join(affected)}."
    )
    action = (
        "Reduce prolonged or strenuous outdoor physical exertion; vulnerable groups (elderly, "
        "pregnant women, children, and those with heart/lung conditions) should minimise outdoor activity. "
        "Check NEA haze advisories at haze.gov.sg."
    )
    return [
        OfficialItem(
            source_id=f"nea:psi:{day_key}:{level}",
            agency_acronym="NEA",
            agency_full_name="National Environment Agency",
            source_channel="NEA Real-Time Air Quality API (data.gov.sg)",
            title=f"Haze Alert: 24-Hour PSI Reaches {label} Range ({max_val})",
            url="https://www.haze.gov.sg/",
            published_at=updated_at,
            excerpt=summary,
            full_text=f"{summary} {action}",
            location_hint=", ".join(affected) if affected else "Islandwide",
            action_hint=action,
            category_hint="Weather",
            is_live_threshold_alert=True,
            severity_level=level,
            incident_key_override=f"nea-psi-haze-{day_key}",
        )
    ]


def _check_pm25() -> list[OfficialItem]:
    data = json.loads(http_get_text(PM25_URL))
    items_list = data.get("data", {}).get("items", [])
    if not items_list:
        return []
    latest = items_list[0]
    readings = latest.get("readings", {}).get("pm25_one_hourly", {})
    if not readings:
        return []

    regional = {k: int(v) for k, v in readings.items() if isinstance(v, (int, float))}
    if not regional:
        return []

    max_region = max(regional, key=regional.get)
    max_val = regional[max_region]
    matched = None
    for threshold, level, label in PM25_THRESHOLDS:
        if max_val >= threshold:
            matched = (level, label)
            break
    if not matched:
        return []

    level, label = matched
    affected = [f"{r.title()} ({v} ug/m3)" for r, v in sorted(regional.items()) if v >= 56]
    updated_at = _parse_iso(latest.get("updateTimestamp") or latest.get("timestamp", ""))
    day_key = updated_at.strftime("%Y%m%d")
    summary = (
        f"1-hour PM2.5 concentration has reached {label} levels ({max_val} ug/m3 in {max_region.title()} Singapore). "
        f"Elevated regions: {', '.join(affected)}."
    )
    action = (
        "Limit strenuous outdoor activity in affected areas; vulnerable individuals should stay indoors "
        "and monitor updates at haze.gov.sg."
    )
    return [
        OfficialItem(
            source_id=f"nea:pm25:{day_key}:{level}",
            agency_acronym="NEA",
            agency_full_name="National Environment Agency",
            source_channel="NEA Real-Time PM2.5 API (data.gov.sg)",
            title=f"Air Quality Alert: 1-Hour PM2.5 Reaches {label} Band ({max_val} ug/m3)",
            url="https://www.haze.gov.sg/",
            published_at=updated_at,
            excerpt=summary,
            full_text=f"{summary} {action}",
            location_hint=", ".join(affected) if affected else "Islandwide",
            action_hint=action,
            category_hint="Weather",
            is_live_threshold_alert=True,
            severity_level=level,
            incident_key_override=f"nea-pm25-haze-{day_key}",
        )
    ]


def fetch_data_gov_sg_alerts() -> list[OfficialItem]:
    """Check real-time official NEA air quality APIs for threshold breaches."""
    items: list[OfficialItem] = []
    for label, fn in (("PSI", _check_psi), ("PM2.5", _check_pm25)):
        try:
            items.extend(fn())
        except Exception as exc:
            logger.warning("data.gov.sg %s fetch failed: %s", label, exc)
    return items
