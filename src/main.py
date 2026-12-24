"""Main CLI entrypoint for the 24/7 Singapore Government Urgent Alert Monitor."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import timedelta
from pathlib import Path

from .classifier import classify_item
from .deduplicator import consolidate_batch, evaluate_against_state
from .emailer import send_alert_email
from .models import AlertStateRecord, now_sgt
from .sources import fetch_all_sources
from .state import AlertStateStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sg_gov_alerts")


def run_monitor(
    state_path: Path,
    max_age_hours: int = 36,
    dry_run: bool = False,
    seed_baseline: bool = False,
) -> int:
    """Execute one polling cycle across all verified official Singapore government sources."""
    current = now_sgt()
    cutoff = current - timedelta(hours=max_age_hours)

    store = AlertStateStore(state_path)
    store.load()

    items, warnings = fetch_all_sources()
    logger.info(
        "Fetched %d total raw official items (%d source warnings) at %s",
        len(items),
        len(warnings),
        current.strftime("%d %b %Y, %H:%M SGT"),
    )

    # Filter to recent items (or live environmental threshold alerts).
    recent_items = [
        it for it in items if it.is_live_threshold_alert or it.published_at >= cutoff
    ]
    logger.info("Evaluating %d recent items (within last %d hours)", len(recent_items), max_age_hours)

    qualifying: list = []
    for item in recent_items:
        decision = classify_item(item, fetch_excerpt_if_thin=not seed_baseline)
        if decision.qualifies:
            qualifying.append((item, decision))
        else:
            logger.debug("Suppressed [%s] %s -> %s", item.agency_acronym, item.title[:70], decision.reason)

    consolidated = consolidate_batch(qualifying)
    logger.info("%d consolidated qualifying alert(s) after within-run deduplication", len(consolidated))

    sent_count = 0
    for item, decision in consolidated:
        should_send, is_update, canonical_id = evaluate_against_state(item, decision, store)
        decision.is_update = is_update
        decision.canonical_id = canonical_id

        if not should_send:
            logger.info("Deduplicated (already alerted): [%s] %s", item.agency_acronym, item.title[:80])
            continue

        if seed_baseline:
            store.upsert(
                AlertStateRecord(
                    canonical_id=canonical_id,
                    agency_acronym=item.agency_acronym,
                    category=decision.category,
                    title=item.title,
                    url=item.url,
                    first_alerted_at_sgt=current.isoformat(timespec="seconds"),
                    last_updated_at_sgt=item.published_iso_sgt(),
                    facts_fingerprint=decision.facts_fingerprint,
                    severity_level=item.severity_level,
                    status="baseline_preexisting",
                    source_urls=[item.url],
                    facts_summary=decision.why_this_matters[:200],
                )
            )
            logger.info("Baseline-seeded: [%s] %s", item.agency_acronym, item.title[:80])
            continue

        send_alert_email(item, decision, dry_run=dry_run)
        sent_count += 1

        if not dry_run:
            store.upsert(
                AlertStateRecord(
                    canonical_id=canonical_id,
                    agency_acronym=item.agency_acronym,
                    category=decision.category,
                    title=item.title,
                    url=item.url,
                    first_alerted_at_sgt=current.isoformat(timespec="seconds"),
                    last_updated_at_sgt=item.published_iso_sgt(),
                    facts_fingerprint=decision.facts_fingerprint,
                    severity_level=item.severity_level,
                    status="alerted",
                    source_urls=[item.url],
                    facts_summary=decision.why_this_matters[:200],
                )
            )

    if not dry_run:
        written = store.save(force=seed_baseline)
        if written:
            logger.info("Updated state file %s (%d records)", state_path, len(store.records))
        else:
            logger.info("No state changes; state file unchanged.")

    logger.info("Run complete: %d alert(s) %s.", sent_count, "previewed" if dry_run else "sent")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="24/7 Singapore Government Urgent Public Alert Monitor")
    parser.add_argument(
        "--state-file",
        type=Path,
        default=Path("state/alerts_state.json"),
        help="Path to persistent deduplication state JSON file",
    )
    parser.add_argument(
        "--max-age-hours",
        type=int,
        default=36,
        help="Maximum item age in hours to consider (default: 36)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Evaluate live feeds and print matching emails without sending or modifying state",
    )
    parser.add_argument(
        "--seed-baseline",
        action="store_true",
        help="Record currently live qualifying items as baseline without sending emails",
    )
    args = parser.parse_args(argv)
    return run_monitor(
        state_path=args.state_file,
        max_age_hours=args.max_age_hours,
        dry_run=args.dry_run,
        seed_baseline=args.seed_baseline,
    )


if __name__ == "__main__":
    sys.exit(main())
