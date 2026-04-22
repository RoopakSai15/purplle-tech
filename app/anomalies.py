from datetime import datetime, timezone, timedelta
from app.database import get_conn


def get_anomalies(store_id: str):
    anomalies = []
    now = datetime.now(timezone.utc)

    with get_conn() as conn:
        # Queue spike: queue_depth > 3
        queue_spike = conn.execute(
            """
            SELECT MAX(queue_depth) as max_q FROM events
            WHERE store_id=? AND event_type='BILLING_QUEUE_JOIN'
            AND timestamp > datetime('now', '-30 minutes')
        """,
            (store_id,),
        ).fetchone()["max_q"]

        if queue_spike and queue_spike > 3:
            anomalies.append(
                {
                    "type": "BILLING_QUEUE_SPIKE",
                    "severity": "CRITICAL" if queue_spike > 6 else "WARN",
                    "detail": f"Queue depth reached {queue_spike}",
                    "suggested_action": "Open additional billing counter or redirect staff.",
                }
            )

        # Dead zone: no visits in 30 min for a zone that had prior activity
        dead_zones = conn.execute(
            """
            SELECT DISTINCT zone_id FROM events
            WHERE store_id=? AND is_staff=0 AND zone_id IS NOT NULL
            AND zone_id NOT IN (
                SELECT DISTINCT zone_id FROM events
                WHERE store_id=? AND is_staff=0
                AND timestamp > datetime('now', '-30 minutes')
            )
        """,
            (store_id, store_id),
        ).fetchall()

        for row in dead_zones:
            anomalies.append(
                {
                    "type": "DEAD_ZONE",
                    "severity": "INFO",
                    "detail": f"No customer visits in zone '{row['zone_id']}' for 30+ minutes.",
                    "suggested_action": "Check camera feed or reassign floor staff to engage customers.",
                }
            )

        # Conversion drop (simplified — compares billing vs entry)
        total = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) FROM events
            WHERE store_id=? AND is_staff=0
        """,
            (store_id,),
        ).fetchone()[0]

        billing = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) FROM events
            WHERE store_id=? AND is_staff=0 AND zone_id='BILLING'
        """,
            (store_id,),
        ).fetchone()[0]

        if total > 5 and billing / total < 0.1:
            anomalies.append(
                {
                    "type": "CONVERSION_DROP",
                    "severity": "WARN",
                    "detail": f"Only {billing}/{total} visitors reached billing ({round(billing / total * 100, 1)}%).",
                    "suggested_action": "Review floor layout or staff placement to guide customers toward checkout.",
                }
            )

    return {"store_id": store_id, "anomalies": anomalies}
