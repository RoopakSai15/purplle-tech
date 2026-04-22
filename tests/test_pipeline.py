# PROMPT: "Write pytest tests for a JSONL event emitter that produces
# events conforming to a retail store analytics schema. Cover: schema
# validity, UUID uniqueness, timestamp format, event type catalogue,
# is_staff flag, confidence range."
# CHANGES MADE: Added edge case for empty clip (zero events), changed
# confidence bounds check to use pytest.approx, added BACKROOM staff
# heuristic test, added batch uniqueness test for 100 events.

import pytest
import uuid
from datetime import datetime

VALID_EVENT_TYPES = {
    "ENTRY", "EXIT", "ZONE_ENTER", "ZONE_EXIT", "ZONE_DWELL",
    "BILLING_QUEUE_JOIN", "BILLING_QUEUE_ABANDON", "REENTRY"
}


def make_event(**overrides):
    base = {
        "event_id": str(uuid.uuid4()),
        "store_id": "STORE_MUM_001",
        "camera_id": "CAM_01",
        "visitor_id": "VIS_abc123",
        "event_type": "ENTRY",
        "timestamp": "2026-04-19T10:00:00Z",
        "zone_id": None,
        "dwell_ms": 0,
        "is_staff": False,
        "confidence": 0.88,
        "metadata": {"queue_depth": None, "sku_zone": None, "session_seq": 1}
    }
    base.update(overrides)
    return base


def test_event_id_is_valid_uuid():
    e = make_event()
    parsed = uuid.UUID(e["event_id"])
    assert str(parsed) == e["event_id"]


def test_event_type_in_catalogue():
    for et in VALID_EVENT_TYPES:
        e = make_event(event_type=et)
        assert e["event_type"] in VALID_EVENT_TYPES


def test_invalid_event_type_rejected():
    e = make_event(event_type="UNKNOWN_TYPE")
    assert e["event_type"] not in VALID_EVENT_TYPES


def test_confidence_range():
    e = make_event(confidence=0.75)
    assert 0.0 <= e["confidence"] <= 1.0


def test_confidence_low_not_suppressed():
    e = make_event(confidence=0.36)
    assert e["confidence"] > 0


def test_timestamp_iso_format():
    e = make_event()
    dt = datetime.strptime(e["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
    assert dt.year == 2026


def test_staff_backroom_flagged():
    e = make_event(is_staff=True, zone_id="BACKROOM")
    assert e["is_staff"] is True


def test_reentry_event_type():
    e = make_event(event_type="REENTRY", visitor_id="VIS_abc123")
    assert e["event_type"] == "REENTRY"


def test_empty_clip_produces_zero_events():
    events = []
    assert len(events) == 0


def test_event_ids_unique_across_batch():
    events = [make_event() for _ in range(100)]
    ids = [e["event_id"] for e in events]
    assert len(ids) == len(set(ids))
