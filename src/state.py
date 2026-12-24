"""Persistent deduplication state stored in JSON (committed by GitHub Actions)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .models import AlertStateRecord, now_sgt

MAX_RETAINED_RECORDS = 300


class AlertStateStore:
    """Loads, queries, updates, and persists deduplication state."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.schema_version = 1
        self.created_at_sgt: str = now_sgt().isoformat(timespec="seconds")
        self.last_checked_at_sgt: str = self.created_at_sgt
        self.records: dict[str, AlertStateRecord] = {}
        self._dirty = False

    @property
    def dirty(self) -> bool:
        return self._dirty

    def load(self) -> None:
        if not self.path.exists():
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.schema_version = int(raw.get("schema_version", 1))
        self.created_at_sgt = raw.get("created_at_sgt", self.created_at_sgt)
        self.last_checked_at_sgt = raw.get("last_checked_at_sgt", self.last_checked_at_sgt)
        self.records = {}
        for item in raw.get("alerts", []):
            rec = AlertStateRecord.from_dict(item)
            self.records[rec.canonical_id] = rec

    def find_by_canonical_id(self, canonical_id: str) -> Optional[AlertStateRecord]:
        return self.records.get(canonical_id)

    def find_by_url(self, url: str) -> Optional[AlertStateRecord]:
        norm = url.strip().rstrip("/").lower()
        for rec in self.records.values():
            if rec.url.strip().rstrip("/").lower() == norm:
                return rec
            for src_url in rec.source_urls:
                if src_url.strip().rstrip("/").lower() == norm:
                    return rec
        return None

    def upsert(self, record: AlertStateRecord) -> None:
        existing = self.records.get(record.canonical_id)
        if existing:
            merged_urls = list(dict.fromkeys(existing.source_urls + record.source_urls + [existing.url, record.url]))
            record.source_urls = [u for u in merged_urls if u]
            record.first_alerted_at_sgt = existing.first_alerted_at_sgt or record.first_alerted_at_sgt
        else:
            record.source_urls = list(dict.fromkeys([u for u in record.source_urls + [record.url] if u]))
        self.records[record.canonical_id] = record
        self._dirty = True

    def save(self, force: bool = False) -> bool:
        """Write state to disk if changed (or forced). Returns True if written."""
        if not self._dirty and not force:
            return False
        self.last_checked_at_sgt = now_sgt().isoformat(timespec="seconds")
        # Retain only the newest MAX_RETAINED_RECORDS entries to keep the file compact.
        sorted_records = sorted(
            self.records.values(),
            key=lambda r: r.last_updated_at_sgt or r.first_alerted_at_sgt,
            reverse=True,
        )[:MAX_RETAINED_RECORDS]
        payload = {
            "schema_version": self.schema_version,
            "created_at_sgt": self.created_at_sgt,
            "last_checked_at_sgt": self.last_checked_at_sgt,
            "alerts": [r.to_dict() for r in sorted_records],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        self._dirty = False
        return True
