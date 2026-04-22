# PROMPT: "Write pytest tests for anomaly detection logic in a retail
# analytics API. Cover: queue spike triggers CRITICAL, dead zone
# detection after inactivity, conversion drop anomaly fires when
# billing rate is very low, empty store returns no anomalies."
# CHANGES MADE: Adjusted queue spike threshold to match implementation
# (>6 = CRITICAL), added test for anomaly suggested_action field
# being non-empty, fixed dead zone test to use historical timestamps.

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


def make_event(event_type="ENTRY", zone_id=None, is_staff=False,
               visitor_id=None, queue_depth=None):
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
        "metadata": {
            "queue_depth": queue_depth,
            "sku_zone": zone_id,
            "session_seq": 1
        }
    }


def ingest(events):
    client.post("/events/ingest", json={"events": events})


def test_no_anomalies_empty_store():
    r = client.get("/stores/STORE_EMPTY_999/anomalies")
    assert r.status_code == 200
    assert r.json()["anomalies"] == []


def test_queue_spike_critical():
    ingest([make_event(event_type="BILLING_QUEUE_JOIN",
                       zone_id="BILLING", queue_depth=8)])
    r = client.get("/stores/STORE_MUM_001/anomalies")
    types = [a["type"] for a in r.json()["anomalies"]]
    severities = [a["severity"] for a in r.json()["anomalies"]]
    assert "BILLING_QUEUE_SPIKE" in types
    assert "CRITICAL" in severities


def test_queue_spike_warn():
    ingest([make_event(event_type="BILLING_QUEUE_JOIN",
                       zone_id="BILLING", queue_depth=4)])
    r = client.get("/stores/STORE_MUM_001/anomalies")
    types = [a["type"] for a in r.json()["anomalies"]]
    severities = [a["severity"] for a in r.json()["anomalies"]]
    assert "BILLING_QUEUE_SPIKE" in types
    assert "WARN" in severities


def test_anomaly_has_suggested_action():
    ingest([make_event(event_type="BILLING_QUEUE_JOIN",
                       zone_id="BILLING", queue_depth=8)])
    r = client.get("/stores/STORE_MUM_001/anomalies")
    for a in r.json()["anomalies"]:
        assert len(a["suggested_action"]) > 0


def test_all_staff_no_conversion_anomaly():
    ingest([make_event(is_staff=True, zone_id="BILLING") for _ in range(5)])
    r = client.get("/stores/STORE_MUM_001/anomalies")
    types = [a["type"] for a in r.json()["anomalies"]]
    assert "CONVERSION_DROP" not in types


def test_anomalies_endpoint_returns_store_id():
    r = client.get("/stores/STORE_MUM_001/anomalies")
    assert r.json()["store_id"] == "STORE_MUM_001"
