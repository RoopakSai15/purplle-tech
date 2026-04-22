from app.database import get_conn


def get_store_metrics(store_id: str):
    with get_conn() as conn:
        # Unique customer visitors (exclude staff)
        unique_visitors = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) as cnt
            FROM events
            WHERE store_id=? AND is_staff=0
            AND event_type IN ('ENTRY','ZONE_ENTER','REENTRY')
        """,
            (store_id,),
        ).fetchone()["cnt"]

        # Visitors who reached billing zone
        billing_visitors = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) as cnt
            FROM events
            WHERE store_id=? AND is_staff=0
            AND zone_id='BILLING'
        """,
            (store_id,),
        ).fetchone()["cnt"]

        conversion_rate = (
            round(billing_visitors / unique_visitors, 4) if unique_visitors > 0 else 0.0
        )

        # Avg dwell per zone
        zone_dwell = conn.execute(
            """
            SELECT zone_id, AVG(dwell_ms) as avg_dwell, COUNT(*) as visits
            FROM events
            WHERE store_id=? AND is_staff=0
            AND event_type='ZONE_DWELL' AND zone_id IS NOT NULL
            GROUP BY zone_id
        """,
            (store_id,),
        ).fetchall()

        # Current queue depth
        queue_depth = (
            conn.execute(
                """
            SELECT MAX(queue_depth) as qd
            FROM events
            WHERE store_id=? AND event_type='BILLING_QUEUE_JOIN'
            AND queue_depth IS NOT NULL
        """,
                (store_id,),
            ).fetchone()["qd"]
            or 0
        )

        # Abandonment rate
        joins = conn.execute(
            """
            SELECT COUNT(*) as cnt FROM events
            WHERE store_id=? AND event_type='BILLING_QUEUE_JOIN'
        """,
            (store_id,),
        ).fetchone()["cnt"]

        abandons = conn.execute(
            """
            SELECT COUNT(*) as cnt FROM events
            WHERE store_id=? AND event_type='BILLING_QUEUE_ABANDON'
        """,
            (store_id,),
        ).fetchone()["cnt"]

        abandonment_rate = round(abandons / joins, 4) if joins > 0 else 0.0

        return {
            "store_id": store_id,
            "unique_visitors": unique_visitors,
            "conversion_rate": conversion_rate,
            "billing_visitors": billing_visitors,
            "avg_dwell_per_zone": {
                row["zone_id"]: {
                    "avg_dwell_ms": round(row["avg_dwell"]),
                    "visits": row["visits"],
                }
                for row in zone_dwell
            },
            "current_queue_depth": queue_depth,
            "abandonment_rate": abandonment_rate,
            "data_note": "Dataset provided was incomplete — no store_layout.json or POS data supplied.",
        }
