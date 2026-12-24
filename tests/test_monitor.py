"""Unit tests for Singapore Government Urgent Public Alert Monitor."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from src.classifier import classify_item
from src.deduplicator import consolidate_batch, evaluate_against_state
from src.formatter import build_html_body, build_plain_body, build_subject
from src.models import SGT, AlertStateRecord, OfficialItem
from src.sources.gov_rss import _lookup_gov_agency
from src.state import AlertStateStore


def _make_item(**overrides) -> OfficialItem:
    base = dict(
        source_id="test:1",
        agency_acronym="PUB",
        agency_full_name="PUB, Singapore's National Water Agency",
        source_channel="Official Telegram (@PUBFloodAlerts)",
        title="[Risk of Flash Floods] Due to heavy rain, please avoid Junction of Gul Avenue and Gul Circle",
        url="https://t.me/PUBFloodAlerts/9999",
        published_at=datetime(2026, 12, 24, 14, 30, tzinfo=SGT),
        excerpt="[Risk of Flash Floods] Due to heavy rain, please avoid this location for the next 1 hour: Junction of Gul Avenue and Gul Circle [14:30 hours]",
        full_text="[Risk of Flash Floods] Due to heavy rain, please avoid this location for the next 1 hour: Junction of Gul Avenue and Gul Circle [14:30 hours]",
    )
    base.update(overrides)
    return OfficialItem(**base)


class MonitorTests(unittest.TestCase):
    def test_qualifies_pub_flash_flood(self) -> None:
        item = _make_item()
        decision = classify_item(item, fetch_excerpt_if_thin=False)
        self.assertTrue(decision.qualifies)
        self.assertEqual(decision.category, "Weather")
        self.assertIn("Gul Avenue", decision.location_scope)

    def test_qualifies_sfa_food_recall(self) -> None:
        item = _make_item(
            agency_acronym="SFA",
            agency_full_name="Singapore Food Agency",
            source_channel="Official Website (sfa.gov.sg)",
            title="Recall of Brand X Infant Formula due to presence of cereulide toxin",
            url="https://www.sfa.gov.sg/news-publications/newsroom/recall-brand-x",
            excerpt="Consumers who have purchased the implicated products are advised not to consume them.",
            full_text="SFA has directed the importer to recall Brand X Infant Formula. Consumers who have purchased the implicated products are advised not to consume them.",
        )
        decision = classify_item(item, fetch_excerpt_if_thin=False)
        self.assertTrue(decision.qualifies)
        self.assertEqual(decision.category, "Health & Food")

    def test_suppresses_routine_speech_and_voucher_reminder(self) -> None:
        speech = _make_item(
            agency_acronym="MTI",
            agency_full_name="Ministry of Trade and Industry",
            title="Opening Remarks by Minister at Singapore Trade Symposium 2026",
            url="https://www.mti.gov.sg/newsroom/speech-2026",
            excerpt="Minister delivered opening remarks at the annual trade symposium and signed an MOU.",
            full_text="Minister delivered opening remarks at the annual trade symposium and signed an MOU.",
        )
        self.assertFalse(classify_item(speech, fetch_excerpt_if_thin=False).qualifies)

        voucher = _make_item(
            agency_acronym="Gov.sg",
            agency_full_name="Government of Singapore (Gov.sg)",
            title="Your CDC & SG60 Vouchers are expiring soon!",
            url="https://t.me/Govsg/1234",
            excerpt="Use or donate your remaining CDC Vouchers by 31 December 2026.",
            full_text="Use or donate your remaining CDC Vouchers by 31 December 2026.",
        )
        self.assertFalse(classify_item(voucher, fetch_excerpt_if_thin=False).qualifies)

        routine_arrest = _make_item(
            agency_acronym="SPF",
            agency_full_name="Singapore Police Force",
            title="Four Women Arrested For Involvement In Vice-Related Activities",
            url="https://www.police.gov.sg/media-hub/news/2026/12/20261224_vice",
            excerpt="Police arrested four women during routine enforcement checks.",
            full_text="Police arrested four women during routine enforcement checks.",
        )
        self.assertFalse(classify_item(routine_arrest, fetch_excerpt_if_thin=False).qualifies)

    def test_strict_gov_sg_domain_enforcement(self) -> None:
        self.assertIsNotNone(_lookup_gov_agency("https://www.sfa.gov.sg/news"))
        self.assertIsNotNone(_lookup_gov_agency("https://www.police.gov.sg/media-hub/news"))
        self.assertIsNone(_lookup_gov_agency("https://www.straitstimes.com/singapore"))
        self.assertIsNone(_lookup_gov_agency("https://fake-gov.sg.evil.com/alert"))

    def test_cross_agency_consolidation_prefers_originating_agency(self) -> None:
        orig = _make_item(
            agency_acronym="SFA",
            agency_full_name="Singapore Food Agency",
            title="Recall of Tasti Snak Logs due to metal wire",
            url="https://www.sfa.gov.sg/recall-tasti",
            excerpt="SFA directs recall of Tasti Snak Logs due to possible presence of metal wire.",
            full_text="SFA directs recall of Tasti Snak Logs due to possible presence of metal wire.",
        )
        mirror = _make_item(
            agency_acronym="Gov.sg",
            agency_full_name="Government of Singapore (Gov.sg)",
            title="Recall of Tasti Snak Logs due to metal wire",
            url="https://t.me/Govsg/8888",
            excerpt="SFA directs recall of Tasti Snak Logs.",
            full_text="SFA directs recall of Tasti Snak Logs.",
        )
        d1 = classify_item(orig, fetch_excerpt_if_thin=False)
        d2 = classify_item(mirror, fetch_excerpt_if_thin=False)
        consolidated = consolidate_batch([(mirror, d2), (orig, d1)])
        self.assertEqual(len(consolidated), 1)
        self.assertEqual(consolidated[0][0].agency_acronym, "SFA")

    def test_state_deduplication_and_material_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = AlertStateStore(Path(tmp) / "state.json")
            item = _make_item()
            decision = classify_item(item, fetch_excerpt_if_thin=False)

            should_send, is_update, cid = evaluate_against_state(item, decision, store)
            self.assertTrue(should_send)
            self.assertFalse(is_update)

            store.upsert(
                AlertStateRecord(
                    canonical_id=cid,
                    agency_acronym=item.agency_acronym,
                    category=decision.category,
                    title=item.title,
                    url=item.url,
                    first_alerted_at_sgt=item.published_iso_sgt(),
                    last_updated_at_sgt=item.published_iso_sgt(),
                    facts_fingerprint=decision.facts_fingerprint,
                    severity_level=1,
                    status="alerted",
                    source_urls=[item.url],
                    facts_summary=decision.why_this_matters,
                )
            )

            # Exact repost suppressed
            should_send2, _, _ = evaluate_against_state(item, decision, store)
            self.assertFalse(should_send2)

            # Material update from same agency triggers [UPDATE]
            updated_item = _make_item(
                title="[Update] Risk of Flash Floods extended at Junction of Gul Avenue and Gul Circle",
                url="https://t.me/PUBFloodAlerts/10000",
                excerpt="Update: Flash flood confirmed at Junction of Gul Avenue and Gul Circle; road currently impassable.",
                full_text="Update: Flash flood confirmed at Junction of Gul Avenue and Gul Circle; road currently impassable.",
            )
            upd_decision = classify_item(updated_item, fetch_excerpt_if_thin=False)
            should_send3, is_update3, cid3 = evaluate_against_state(updated_item, upd_decision, store)
            self.assertTrue(should_send3)
            self.assertTrue(is_update3)
            self.assertEqual(cid3, cid)

    def test_exact_email_format(self) -> None:
        item = _make_item()
        decision = classify_item(item, fetch_excerpt_if_thin=False)
        subject = build_subject(item, decision)
        self.assertTrue(subject.startswith("[SG URGENT ALERT] PUB: "))
        self.assertTrue(subject.endswith("(24 Dec 2026, 14:30 SGT)"))

        body = build_plain_body(item, decision)
        for required_label in (
            "Why This Matters:",
            "Key Details:",
            "- Agency / Board:",
            "- Category:",
            "- Source Channel:",
            "- Published / Updated:",
            "- Location / Scope:",
            "- Action Required:",
            "Official Link:",
            "Verified Excerpt:",
        ):
            self.assertIn(required_label, body)

        decision.is_update = True
        self.assertTrue(build_subject(item, decision).startswith("[SG ALERT UPDATE] PUB: "))
        self.assertIn("[UPDATE]", build_html_body(item, decision))


if __name__ == "__main__":
    unittest.main()
