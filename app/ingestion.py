import logging
from datetime import datetime, timezone
from app.database import get_conn
from app.models import StoreEvent


VALID_EVENT_TYPES = {
    "ENTRY",
    "EXIT",
    "ZONE_ENTER",
    "ZONE_EXIT",
    "ZONE_DWELL",
    "BILLING_QUEUE_JOIN",
    "BILLING_QUEUE",
    "REENTRY",
}


def ingest_events(events: list[StoreEvent]):
    accepted = 0
    duplicates = 0
    errors = 0
    error_details = []

    with get_conn() as conn:
        for event in events:
            try:
                if event.event_type not in VALID_EVENT_TYPES:
                    errors += 1
                    error_details.append(
                        f"{event.event_id}: invalid event type '{event.event_type}'"
                    )
                    continue

                try:
                    conn.execute(
                        """
                        INSERT INTO events (
                            event_id, store_id, camera_id, visitor_id,
                            event_type, timestamp, zone_id, dwell_ms,
                            is_staff, confidence, queue_depth, sku_zone, session_seq
                        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                        (
                            event.event_id,
                            event.store_id,
                            event.camera_id,
                            event.visitor_id,
                            event.event_type,
                            event.timestamp,
                            event.zone_id,
                            event.dwell_ms,
                            int(event.is_staff),
                            event.confidence,
                            event.metadata.queue_depth if event.metadata else None,
                            event.metadata.sku_zone if event.metadata else None,
                            event.metadata.session_seq if event.metadata else None,
                        ),
                    )
                    accepted += 1
                except Exception as e:
                    if "UNIQUE constraint" in str(e):
                        duplicates += 1
                    else:
                        raise

            except Exception as e:
                errors += 1
                error_details.append(f"{event.event_id}: {str(e)}")

    return accepted, duplicates, errors, error_details
