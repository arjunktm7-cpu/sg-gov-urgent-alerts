"""Core data models for the Singapore Government Urgent Alert Monitor."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

SGT = timezone(timedelta(hours=8))

ALLOWED_CATEGORIES = (
    "Safety",
    "Transport",
    "Utility",
    "Health & Food",
    "Weather",
    "Policy",
    "Scam & Cyber",
)


@dataclass
class OfficialItem:
    """A raw item fetched from a verified official Singapore government source."""

    source_id: str
    agency_acronym: str
    agency_full_name: str
    source_channel: str
    title: str
    url: str
    published_at: datetime  # Always timezone-aware (SGT)
    excerpt: str
    full_text: str = ""
    location_hint: str = ""
    action_hint: str = ""
    category_hint: str = ""
    is_live_threshold_alert: bool = False
    severity_level: int = 1  # Used to detect material escalation (e.g. PSI tiers)
    incident_key_override: str = ""

    def published_sgt_str(self) -> str:
        dt = self.published_at.astimezone(SGT)
        return dt.strftime("%d %b %Y, %H:%M SGT")

    def published_iso_sgt(self) -> str:
        return self.published_at.astimezone(SGT).isoformat(timespec="seconds")


@dataclass
class AlertDecision:
    """Result of evaluating an OfficialItem through the strict alert filter."""

    qualifies: bool
    reason: str
    category: str = ""
    short_headline: str = ""
    why_this_matters: str = ""
    location_scope: str = "Not specified"
    action_required: str = "Monitor official channels for updates."
    verified_excerpt: str = ""
    is_update: bool = False
    canonical_id: str = ""
    facts_fingerprint: str = ""


@dataclass
class AlertStateRecord:
    """Persisted record of a previously alerted (or baseline-seeded) incident."""

    canonical_id: str
    agency_acronym: str
    category: str
    title: str
    url: str
    first_alerted_at_sgt: str
    last_updated_at_sgt: str
    facts_fingerprint: str
    severity_level: int = 1
    status: str = "alerted"  # "alerted" | "baseline_preexisting"
    source_urls: list[str] = field(default_factory=list)
    facts_summary: str = ""

    def to_dict(self) -> dict:
        return {
            "canonical_id": self.canonical_id,
            "agency_acronym": self.agency_acronym,
            "category": self.category,
            "title": self.title,
            "url": self.url,
            "first_alerted_at_sgt": self.first_alerted_at_sgt,
            "last_updated_at_sgt": self.last_updated_at_sgt,
            "facts_fingerprint": self.facts_fingerprint,
            "severity_level": self.severity_level,
            "status": self.status,
            "source_urls": self.source_urls,
            "facts_summary": self.facts_summary,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AlertStateRecord":
        return cls(
            canonical_id=data["canonical_id"],
            agency_acronym=data.get("agency_acronym", "GOV"),
            category=data.get("category", "Policy"),
            title=data.get("title", ""),
            url=data.get("url", ""),
            first_alerted_at_sgt=data.get("first_alerted_at_sgt", ""),
            last_updated_at_sgt=data.get("last_updated_at_sgt", ""),
            facts_fingerprint=data.get("facts_fingerprint", ""),
            severity_level=int(data.get("severity_level", 1)),
            status=data.get("status", "alerted"),
            source_urls=list(data.get("source_urls", [])),
            facts_summary=data.get("facts_summary", ""),
        )


def now_sgt() -> datetime:
    return datetime.now(SGT)


def parse_sgt_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=SGT)
        return dt.astimezone(SGT)
    except ValueError:
        return None
