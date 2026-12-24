"""Cross-agency & cross-platform deduplication and material [UPDATE] detection."""

from __future__ import annotations

import hashlib
import re

from .models import AlertDecision, AlertStateRecord, OfficialItem
from .state import AlertStateStore

_STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "from", "by", "with", "and", "or",
    "due", "is", "are", "was", "were", "has", "have", "be", "singapore", "government", "official",
    "advisory", "alert", "update", "notice", "statement", "media", "release", "news", "police",
    "authority", "ministry", "agency", "board", "public", "urgent", "important", "reminder",
}

_UPDATE_MARKER_RE = re.compile(r"\b(?:update\s*\d*|updated|addendum|extended|revised|all[- ]clear|resumed)\b", re.I)


def _extract_tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", text.lower())
    return {w for w in words if w not in _STOPWORDS}


def compute_canonical_id(item: OfficialItem, decision: AlertDecision) -> str:
    """Create a stable canonical ID for an incident across agencies and platforms."""
    if item.incident_key_override:
        return item.incident_key_override

    date_bucket = item.published_at.strftime("%Y%m%d")
    tokens = sorted(_extract_tokens(f"{item.title} {decision.location_scope}"))[:6]
    sig = f"{decision.category.lower()}|{date_bucket}|{'-'.join(tokens)}"
    digest = hashlib.sha1(sig.encode("utf-8")).hexdigest()[:12]
    prefix = re.sub(r"[^a-z0-9]+", "-", decision.category.lower()).strip("-")
    return f"{prefix}-{date_bucket}-{digest}"


def _token_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    jaccard = inter / len(a | b)
    overlap = inter / min(len(a), len(b))
    # High overlap catches follow-up updates with shorter or extended titles.
    return max(jaccard, overlap * 0.85 if inter >= 3 else jaccard)


def _find_matching_record(
    item: OfficialItem,
    decision: AlertDecision,
    canonical_id: str,
    store: AlertStateStore,
) -> AlertStateRecord | None:
    """Find an existing state record by canonical ID, URL, or cross-agency topic overlap."""
    by_id = store.find_by_canonical_id(canonical_id)
    if by_id:
        return by_id

    by_url = store.find_by_url(item.url)
    if by_url:
        return by_url

    # Cross-agency / cross-platform similarity check (e.g. Gov.sg mirroring MOH or SPF, or follow-up updates).
    item_tokens = _extract_tokens(f"{item.title} {decision.location_scope}")
    item_day = item.published_at.strftime("%Y-%m-%d")
    for rec in store.records.values():
        if rec.category != decision.category:
            continue
        # Only match incidents from roughly the same timeframe (within ~2 days).
        rec_day = (rec.last_updated_at_sgt or rec.first_alerted_at_sgt)[:10]
        if rec_day and abs(int(rec_day.replace("-", "")) - int(item_day.replace("-", ""))) > 2:
            continue
        rec_tokens = _extract_tokens(rec.title)
        if _token_similarity(item_tokens, rec_tokens) >= 0.45:
            return rec

    return None


def consolidate_batch(
    candidates: list[tuple[OfficialItem, AlertDecision]],
) -> list[tuple[OfficialItem, AlertDecision]]:
    """Deduplicate items discovered in the same 5-minute run (prefer originating agency over Gov.sg)."""
    # Sort so direct official sources precede gov_rss discovery and originating agencies precede Gov.sg mirrors.
    ordered = sorted(
        candidates,
        key=lambda pair: (
            1 if pair[0].agency_acronym.lower() == "gov.sg" else 0,
            1 if pair[0].source_id.startswith("govrss:") else 0,
            -len(pair[0].excerpt),
            -pair[0].published_at.timestamp(),
        ),
    )

    kept: list[tuple[OfficialItem, AlertDecision]] = []
    kept_tokens: list[tuple[str, set[str], str]] = []

    for item, decision in ordered:
        cid = compute_canonical_id(item, decision)
        decision.canonical_id = cid
        tokens = _extract_tokens(f"{item.title} {decision.location_scope}")
        norm_url = item.url.strip().rstrip("/").lower()

        is_dup = False
        for k_cat, k_toks, k_url in kept_tokens:
            if norm_url == k_url:
                is_dup = True
                break
            if k_cat == decision.category and _token_similarity(tokens, k_toks) >= 0.45:
                is_dup = True
                break

        if not is_dup:
            kept.append((item, decision))
            kept_tokens.append((decision.category, tokens, norm_url))

    return kept


def evaluate_against_state(
    item: OfficialItem,
    decision: AlertDecision,
    store: AlertStateStore,
) -> tuple[bool, bool, str]:
    """Determine whether to send an alert, whether it is an [UPDATE], and the canonical ID.

    Returns: (should_send, is_update, canonical_id)
    """
    canonical_id = decision.canonical_id or compute_canonical_id(item, decision)
    existing = _find_matching_record(item, decision, canonical_id, store)

    if existing is None:
        return True, False, canonical_id

    # Same URL already recorded -> never re-alert unless severity increased (e.g., live PSI API).
    norm_url = item.url.strip().rstrip("/").lower()
    existing_urls = {u.strip().rstrip("/").lower() for u in existing.source_urls + [existing.url]}
    if norm_url in existing_urls:
        if item.is_live_threshold_alert and item.severity_level > existing.severity_level:
            return True, True, existing.canonical_id
        return False, False, existing.canonical_id

    # Different URL / post for the same incident: send [UPDATE] ONLY if material new facts exist.
    if item.severity_level > existing.severity_level:
        return True, True, existing.canonical_id

    has_update_marker = bool(_UPDATE_MARKER_RE.search(f"{item.title} {item.excerpt}"))
    same_agency = item.agency_acronym.lower() == existing.agency_acronym.lower()
    if (
        existing.status != "baseline_preexisting"
        and has_update_marker
        and same_agency
        and decision.facts_fingerprint != existing.facts_fingerprint
    ):
        return True, True, existing.canonical_id

    # Otherwise it's a cross-agency mirror or duplicate repost -> suppress.
    return False, False, existing.canonical_id
