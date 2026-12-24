"""Strict signal-to-noise classifier for Singapore government official updates.

Layer 1: Deterministic rule engine (always active, zero external dependencies).
Layer 2: Optional Gemini verifier (activated automatically if GEMINI_API_KEY is set).
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import urllib.request
from typing import Optional

from .models import ALLOWED_CATEGORIES, AlertDecision, OfficialItem
from .sources.agency_html import fetch_article_excerpt

logger = logging.getLogger(__name__)

# Routine / non-urgent patterns to suppress unless an active emergency keyword overrides them.
ROUTINE_SUPPRESS_PATTERNS = [
    r"\bspeech\b",
    r"\bkeynote\b",
    r"\bopening remarks\b",
    r"\bclosing remarks\b",
    r"\bparliamentary\b",
    r"\bwritten reply\b",
    r"\boral reply\b",
    r"\bcommittee of supply\b",
    r"\bmou\b",
    r"\bmemorandum of understanding\b",
    r"\bbilateral\b",
    r"\bstate visit\b",
    r"\bofficial visit\b",
    r"\bawards?\b",
    r"\bscholarship\b",
    r"\banniversary\b",
    r"\bhappy\s+(?:new year|christmas|deepavali|hari raya|chinese new year|national day)\b",
    r"\bfestive greetings?\b",
    r"\bcommunity outreach\b",
    r"\bcarnival\b",
    r"\brecruitment\b",
    r"\bcareer fair\b",
    r"\btender\b",
    r"\bprovisional tender\b",
    r"\bsale site\b",
    r"\blabour market report\b",
    r"\bconsumer price developments\b",
    r"\bquarterly report\b",
    r"\bannual report\b",
    r"\bstatistics\b",
    r"\bmonthly patch\b",
    r"\bsecurity bulletin\b",
    r"\badr news bulletin\b",
    r"\bvouchers? (?:are )?expiring\b",
    r"\bthis week in transport\b",
    r"\blaunches? (?:third|second|new)?\s*.*campaign\b",
    r"\bbook launch\b",
    r"\bforum\b",
    r"\bconference\b",
    r"\bsymposium\b",
    r"\bconvicted and sentenced\b",
    r"\bcharged (?:in court|for)\b",
    r"\barrested for (?:vice|housebreaking|shop theft|drug|cheating|loanshark|unlicensed moneylending)\b",
    r"\binvestigated in (?:island-?wide|multi-agency) enforcement\b",
    r"\bpolice recover\b",
    r"\bstep up enforcement\b",
]

# High-precision urgent/actionable category rules: (category, list of regexes).
URGENT_RULES: list[tuple[str, list[str]]] = [
    (
        "Weather",
        [
            r"\bflash flood(?:s|ing)?\b",
            r"\brisk of flash flood\b",
            r"\bheavy rain expected\b",
            r"\bsevere (?:weather|thunderstorm|storm)\b",
            r"\bhaze alert\b",
            r"\bpsi reaches\b",
            r"\bpm2\.5 reaches\b",
            r"\bflood warning\b",
        ],
    ),
    (
        "Health & Food",
        [
            r"\brecall of\b",
            r"\bfood recall\b",
            r"\bproduct recall\b",
            r"\bdirected (?:the )?importers? .* to recall\b",
            r"\bunsafe for consumption\b",
            r"\bhsa (?:warns|alert|alerts)\b",
            r"\badulterated\b.*\b(?:steroid|potent|banned|medicinal)\b",
            r"\bserious adverse effects?\b",
            r"\bsuspension and recall\b",
            r"\bstop using\b.*\b(?:immediately|product)\b",
            r"\bdisease outbreak\b",
            r"\boutbreak of\b",
            r"\burgent (?:health|moh|hsa|sfa) advisory\b",
            r"\bdengue (?:cluster|alert|outbreak)\b.*\b(?:high|red|urgent|surge)\b",
            r"\bfood poisoning\b.*\b(?:outbreak|suspended|closure)\b",
        ],
    ),
    (
        "Transport",
        [
            r"\b(?:mrt|lrt|train)\s+(?:service\s+)?(?:disruption|delay|fault|suspended|unavailable)\b",
            r"\bno train service\b",
            r"\bfree regular bus\b.*\bbridging\b",
            r"\bexpressway\s+(?:closed|closure|blocked)\b",
            r"\b(?:pie|aye|cte|ecp|bke|sle|tpe|kje|mce|nce)\b.*\b(?:closed|closure|blocked|major accident)\b",
            r"\broad closure\b.*\b(?:immediate|urgent|emergency|today|tonight)\b",
            r"\btraffic arrangements?\b.*\b(?:closure|diversion|closed)\b",
            r"\b(?:woodlands|tuas)\s+checkpoint\b.*\b(?:heavy|disruption|closure|closed|system)\b",
            r"\bflight\s+(?:disruption|suspended|grounded|closure)\b",
            r"\bairport\b.*\b(?:evacuat|closed|suspended|disruption)\b",
        ],
    ),
    (
        "Utility",
        [
            r"\bwater\s+(?:supply\s+)?(?:disruption|interruption|cut|outage)\b",
            r"\bwater\s+pipe\s+(?:burst|leak)\b",
            r"\b(?:power|electricity)\s+(?:outage|disruption|failure|blackout)\b",
            r"\b(?:telecom|mobile|broadband|network|singtel|starhub|m1|simba)\s+(?:outage|disruption)\b",
            r"\b(?:singpass|corppass|dbs|ocbc|uob|paynow|nets)\b.*\b(?:outage|disruption|unavailable|down)\b",
            r"\bmajor\s+(?:service\s+)?(?:outage|downtime|disruption)\b",
        ],
    ),
    (
        "Safety",
        [
            r"\bappeal for (?:information|witnesses?|next-of-kin)\b",
            r"\bmissing (?:person|man|woman|boy|girl|child|teenager|elderly)\b",
            r"\bpolice (?:shot|shots fired|armed|standoff|evacuat)\b",
            r"\bman shot\b",
            r"\bfire at\b.*\b(?:evacuat|scdf|rescue|injur|fatal)\b",
            r"\b(?:explosion|gas leak|hazmat|chemical leak|building collapse)\b",
            r"\bterror(?:ism|ist)?\s+(?:alert|advisory|threat)\b",
            r"\bsecurity\s+(?:alert|advisory)\b.*\b(?:urgent|heightened|evacuat|avoid)\b",
            r"\bavoid (?:the area|this location)\b",
        ],
    ),
    (
        "Scam & Cyber",
        [
            r"\bpolice advisory on\b.*\b(?:scam|fraudulent|phishing|impersonat)\b",
            r"\b(?:urgent|public)\s+(?:scam|phishing)\s+(?:alert|warning|advisory)\b",
            r"\bactive exploitation\b",
            r"\bactively exploited\b",
            r"\bzero-?day\b",
            r"\bheightened\b.*\bnational cyber threat alert level\b",
            r"\bpatch immediately\b",
            r"\bcyber(?:attack|security incident)\b.*\b(?:urgent|critical|disruption|singapore)\b",
            r"\bmalware\b.*\b(?:android|ios|banking|singapore|scam)\b",
        ],
    ),
    (
        "Policy",
        [
            r"\bwith immediate effect\b",
            r"\btakes effect immediately\b",
            r"\bemergency\s+(?:measure|order|directive|regulation|notice)\b",
            r"\bborder\s+(?:closure|restriction|disruption)\b",
            r"\b(?:ica|cpf|iras|mas|hdb)\b.*\b(?:urgent|emergency|immediate|suspension|disruption)\b",
            r"\btravel advisory\b.*\b(?:defer|avoid|evacuate|leave immediately)\b",
        ],
    ),
]

# Emergency terms that override routine suppression keywords (e.g. a press release titled "Update on Recall").
EMERGENCY_OVERRIDE_RE = re.compile(
    r"\b(?:flash flood|recall of|food recall|product recall|active exploitation|missing person|"
    r"appeal for (?:information|witnesses?)|power outage|water supply disruption|"
    r"train service disruption|man shot|evacuat|hazmat|gas leak|psi reaches|pm2\.5 reaches|"
    r"scam advisory|fraudulent|heightened.*cyber threat)\b",
    re.IGNORECASE,
)

_ROUTINE_COMPILED = [re.compile(p, re.IGNORECASE) for p in ROUTINE_SUPPRESS_PATTERNS]
_URGENT_COMPILED = [
    (cat, [re.compile(p, re.IGNORECASE) for p in patterns])
    for cat, patterns in URGENT_RULES
]


def _clean_truncate(text: str, max_len: int) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."


def _extract_location(text: str, hint: str = "") -> str:
    if hint:
        return hint
    if re.search(r"\bisland-?wide\b|\ball (?:areas|organisations|residents|consumers)\b", text, re.IGNORECASE):
        return "Islandwide"
    m = re.search(
        r"(?:avoid this location[^:]*:\s*|at\s+|along\s+|in\s+|vicinity of\s+)"
        r"([A-Z][A-Za-z0-9\s,&/\-']{3,70}?)(?:\.|\[|\(|$|;|for the next)",
        text,
    )
    if m:
        loc = m.group(1).strip(" ,.-")
        if (
            len(loc) >= 4
            and loc.lower() not in {"singapore", "the", "this", "a", "an"}
            and not loc.lower().startswith("singapore on ")
        ):
            return loc
    if re.search(r"\bin singapore\b", text, re.IGNORECASE):
        return "Islandwide"
    return "Not specified"


def _extract_action(text: str, category: str, hint: str = "") -> str:
    if hint:
        return hint
    # Look for explicit official directives.
    action_sentences: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if re.search(
            r"\b(?:advised to|urged to|please avoid|do not consume|stop using|patch immediately|"
            r"call\s+\d{3,4}|helpline|hotline|dial\s+999|seek medical|avoid the area|"
            r"cooperate with|check\s+\S+\.gov\.sg)\b",
            sentence,
            re.IGNORECASE,
        ):
            action_sentences.append(sentence.strip())
        if len(action_sentences) >= 2:
            break
    if action_sentences:
        return _clean_truncate(" ".join(action_sentences), 320)

    defaults = {
        "Weather": "Avoid flood-prone or affected areas and monitor NEA/PUB official updates.",
        "Health & Food": "Do not consume or use affected products; follow official agency instructions and seek medical advice if unwell.",
        "Transport": "Plan alternative routes and allow extra travel time; follow LTA and operator advisories.",
        "Utility": "Follow official restoration updates and conservation/safety instructions from the utility provider.",
        "Safety": "Follow instructions from SPF/SCDF officers on site; dial 999 (Police) or 995 (SCDF) for emergencies.",
        "Scam & Cyber": "Apply official security mitigations/patches promptly; call ScamShield Helpline 1799 if unsure.",
        "Policy": "Review the official notice for immediate requirements or deadlines.",
    }
    return defaults.get(category, "Review the official link for instructions.")


def _make_short_headline(title: str) -> str:
    # Keep informative bracket prefixes like [Risk of Flash Floods] as clean readable text.
    clean = re.sub(r"^\[([^\]]+)\]\s*", r"\1: ", title).strip()
    clean = re.sub(r"\s+", " ", clean)
    return _clean_truncate(clean, 78)


def _facts_fingerprint(category: str, title: str, excerpt: str, severity_level: int) -> str:
    norm = re.sub(r"\W+", " ", f"{category} {title} {excerpt[:200]} {severity_level}".lower()).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def _verify_with_gemini(item: OfficialItem, draft: AlertDecision) -> Optional[AlertDecision]:
    """Optional Stage-2 LLM verifier using Gemini REST API (pure stdlib, no SDK needed)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

    prompt = (
        "You are a strict Singapore government urgent public alert filter for a resident in Singapore.\n"
        "Decide whether this OFFICIAL Singapore government update requires an IMMEDIATE urgent email alert.\n"
        "ALERT ONLY for real, actionable, urgent public safety, active emergencies, transport/utility disruptions, "
        "food/product recalls, disease outbreaks, severe weather/flood/haze, urgent scam/cyber threats, or immediate "
        "high-impact policy/border changes.\n"
        "SUPPRESS routine press releases, speeches, enforcement roundups/arrests without ongoing public threat or witness appeal, "
        "tenders, statistics, awards, community recaps, festive greetings, voucher reminders, and evergreen tips.\n"
        "Use ONLY verified facts present in the text below. Never speculate.\n\n"
        f"Agency: {item.agency_full_name} ({item.agency_acronym})\n"
        f"Channel: {item.source_channel}\n"
        f"Published (SGT): {item.published_sgt_str()}\n"
        f"Title: {item.title}\n"
        f"Text: {item.full_text[:1800]}\n\n"
        "Return strict JSON with keys:\n"
        '{"qualifies": bool, "reason": str, "category": one of ["Safety","Transport","Utility","Health & Food","Weather","Policy","Scam & Cyber"], '
        '"short_headline": str (<=75 chars), "why_this_matters": str (1-2 concise calm sentences), '
        '"location_scope": str, "action_required": str}'
    )

    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")

    try:
        req = urllib.request.Request(
            endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text_out = body["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text_out)
        cat = parsed.get("category", draft.category)
        if cat not in ALLOWED_CATEGORIES:
            cat = draft.category
        return AlertDecision(
            qualifies=bool(parsed.get("qualifies", False)),
            reason=str(parsed.get("reason", "Gemini verification")),
            category=cat,
            short_headline=_make_short_headline(str(parsed.get("short_headline") or draft.short_headline)),
            why_this_matters=str(parsed.get("why_this_matters") or draft.why_this_matters).strip(),
            location_scope=str(parsed.get("location_scope") or draft.location_scope).strip(),
            action_required=str(parsed.get("action_required") or draft.action_required).strip(),
            verified_excerpt=draft.verified_excerpt,
            facts_fingerprint=draft.facts_fingerprint,
        )
    except Exception as exc:
        logger.warning("Optional Gemini verifier failed (falling back to rule engine): %s", exc)
        return None


def classify_item(item: OfficialItem, fetch_excerpt_if_thin: bool = True) -> AlertDecision:
    """Evaluate an OfficialItem and return an AlertDecision."""
    combined = f"{item.title} {item.excerpt} {item.full_text}".strip()

    # Live real-time API threshold breaches (PSI > 100, PM2.5 > 55) always qualify.
    if item.is_live_threshold_alert:
        cat = item.category_hint or "Weather"
        return AlertDecision(
            qualifies=True,
            reason="Real-time official NEA environmental threshold breach",
            category=cat,
            short_headline=_make_short_headline(item.title),
            why_this_matters=item.excerpt,
            location_scope=item.location_hint or "Islandwide",
            action_required=item.action_hint or _extract_action(item.full_text, cat),
            verified_excerpt=item.excerpt[:350],
            facts_fingerprint=_facts_fingerprint(cat, item.title, item.excerpt, item.severity_level),
        )

    # Layer 1A: Check routine suppression patterns unless overridden by an active emergency keyword.
    has_override = bool(EMERGENCY_OVERRIDE_RE.search(combined))
    if not has_override:
        for pat in _ROUTINE_COMPILED:
            if pat.search(combined):
                return AlertDecision(qualifies=False, reason=f"Suppressed routine pattern: {pat.pattern}")

    # Layer 1B: Match high-precision urgent category patterns.
    matched_category = ""
    matched_pattern = ""
    for cat, patterns in _URGENT_COMPILED:
        for pat in patterns:
            if pat.search(combined):
                matched_category = cat
                matched_pattern = pat.pattern
                break
        if matched_category:
            break

    if not matched_category:
        return AlertDecision(qualifies=False, reason="No urgent/actionable criteria matched")

    # Enrich thin excerpts directly from the official .gov.sg page for a verbatim quote.
    excerpt = item.excerpt
    full_text = item.full_text or item.excerpt
    if fetch_excerpt_if_thin and len(excerpt) <= len(item.title) + 10 and ".gov.sg" in item.url:
        fetched = fetch_article_excerpt(item.url)
        if fetched:
            excerpt = fetched
            full_text = f"{item.title}. {fetched}"

    why = excerpt if len(excerpt) <= 240 else excerpt[:237].rsplit(" ", 1)[0] + "..."
    if why.lower() == item.title.lower():
        why = f"{item.agency_full_name} issued an official {matched_category.lower()} update: {item.title}."

    draft = AlertDecision(
        qualifies=True,
        reason=f"Matched urgent rule ({matched_category}: {matched_pattern})",
        category=matched_category,
        short_headline=_make_short_headline(item.title),
        why_this_matters=why,
        location_scope=_extract_location(full_text, item.location_hint),
        action_required=_extract_action(full_text, matched_category, item.action_hint),
        verified_excerpt=_clean_truncate(excerpt, 360),
        facts_fingerprint=_facts_fingerprint(matched_category, item.title, excerpt, item.severity_level),
    )

    # Optional Stage-2 Gemini verification if GEMINI_API_KEY is configured.
    gemini_result = _verify_with_gemini(item, draft)
    return gemini_result if gemini_result is not None else draft
