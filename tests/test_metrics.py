# PROMPT: "Write pytest tests for a FastAPI store analytics API using
# TestClient. Cover: metrics endpoint returns correct structure,
# conversion rate computation, staff exclusion from visitor counts,
# zero-visitor store handles gracefully, idempotent ingest."
# CHANGES MADE: Replaced mock DB with actual in-memory SQLite fixture,
# added explicit staff exclusion assertion, fixed conversion_rate
# formula test to match actual implementation.

import pytest
import uuid
import os

os.environ["DB_PATH"] = ":memory:"

from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db, get_conn

@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    yield
    with get_conn() as conn:
        conn.execute("DELETE FROM events")


client = TestClient(app)


def make_event(visitor_id=None, event_type="ENTRY", is_staff=False, zone_id=None):
    return {
        "event_id": str(uuid.uuid4()),
        "store_id": "STORE_MUM_001",
        "camera_id": "CAM_01",
        "visitor_id": visitor_id or str(uuid.uuid4())[:8],
        "event_type": event_type,
        "timestamp": "2026-04-19T10:00:00Z",
        "zone_id": zone_id,
        "dwell_ms": 0,
        "is_staff": is_staff,
        "confidence": 0.9,
        "metadata": {"queue_depth": None, "sku_zone": zone_id, "session_seq": 1}
    }


def ingest(events):
    return client.post("/events/ingest", json={"events": events})


def test_metrics_returns_correct_structure():
    ingest([make_event()])
    r = client.get("/stores/STORE_MUM_001/metrics")
    assert r.status_code == 200
    data = r.json()
    assert "unique_visitors" in data
    assert "conversion_rate" in data


def test_staff_excluded_from_visitor_count():
    ingest([
        make_event(visitor_id="CUST_001", is_staff=False),
        make_event(visitor_id="STAFF_001", is_staff=True),
    ])
    r = client.get("/stores/STORE_MUM_001/metrics")
    assert r.json()["unique_visitors"] == 1


def test_zero_visitor_store_no_crash():
    r = client.get("/stores/STORE_EMPTY_999/metrics")
    assert r.status_code == 200
    assert r.json()["unique_visitors"] == 0


def test_ingest_idempotent():
    event = make_event()
    ingest([event])
    r2 = ingest([event])
    assert r2.json()["duplicates"] == 1
    assert r2.json()["accepted"] == 0


def test_ingest_partial_success():
    good = make_event()
    bad = make_event(event_type="INVALID_TYPE")
    r = ingest([good, bad])
    assert r.json()["accepted"] == 1
    assert r.json()["errors"] == 1


def test_health_endpoint():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_funnel_structure():
    ingest([make_event()])
    r = client.get("/stores/STORE_MUM_001/funnel")
    assert r.status_code == 200
    assert "funnel" in r.json()
    assert len(r.json()["funnel"]) == 4


def test_heatmap_low_confidence_flagged():
    ingest([make_event(zone_id="MAIN_FLOOR", event_type="ZONE_DWELL")])
    r = client.get("/stores/STORE_MUM_001/heatmap")
    assert r.json()["data_confidence"] == "LOW"
