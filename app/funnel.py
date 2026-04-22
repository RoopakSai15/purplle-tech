from app.database import get_conn


def get_store_funnel(store_id: str):
    with get_conn() as conn:
        total_entries = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) FROM events
            WHERE store_id=? AND is_staff=0
            AND event_type IN ('ENTRY','ZONE_ENTER','REENTRY')
        """,
            (store_id,),
        ).fetchone()[0]

        zone_visitors = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) FROM events
            WHERE store_id=? AND is_staff=0
            AND event_type IN ('ZONE_ENTER','ZONE_DWELL')
            AND zone_id NOT IN ('ENTRY_EXIT','BILLING','BACKROOM')
        """,
            (store_id,),
        ).fetchone()[0]

        billing_visitors = conn.execute(
            """
            SELECT COUNT(DISTINCT visitor_id) FROM events
            WHERE store_id=? AND is_staff=0
            AND zone_id='BILLING'
        """,
            (store_id,),
        ).fetchone()[0]

        # No POS data available — note this explicitly
        purchases = 0

        def drop(a, b):
            return round((a - b) / a * 100, 2) if a > 0 else 0.0

        return {
            "store_id": store_id,
            "funnel": [
                {"stage": "Entry", "visitors": total_entries, "drop_off_pct": 0},
                {
                    "stage": "Zone Visit",
                    "visitors": zone_visitors,
                    "drop_off_pct": drop(total_entries, zone_visitors),
                },
                {
                    "stage": "Billing Queue",
                    "visitors": billing_visitors,
                    "drop_off_pct": drop(zone_visitors, billing_visitors),
                },
                {
                    "stage": "Purchase",
                    "visitors": purchases,
                    "drop_off_pct": None,
                    "note": "POS transaction data not provided in dataset",
                },
            ],
        }
