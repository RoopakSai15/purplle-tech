from datetime import datetime, timezone
from app.database import get_conn


def get_health():
    try:
        with get_conn() as conn:
            stores = conn.execute("""
                SELECT store_id, MAX(timestamp) as last_event
                FROM events GROUP BY store_id
            """).fetchall()

            store_status = {}
            now = datetime.now(timezone.utc)

            for row in stores:
                last_ts = (
                    datetime.fromisoformat(row["last_event"].replace("Z", "+00:00"))
                    if row["last_event"]
                    else None
                )

                lag_minutes = (now - last_ts).total_seconds() / 60 if last_ts else None
                stale = lag_minutes is not None and lag_minutes > 10

                store_status[row["store_id"]] = {
                    "last_event_timestamp": row["last_event"],
                    "lag_minutes": round(lag_minutes, 1) if lag_minutes else None,
                    "status": "STALE_FEED" if stale else "OK",
                }

            return {
                "service": "store-intelligence-api",
                "status": "healthy",
                "checked_at": now.isoformat(),
                "stores": store_status,
            }
    except Exception as e:
        return {
            "service": "store-intelligence-api",
            "status": "unhealthy",
            "error": str(e),
        }
