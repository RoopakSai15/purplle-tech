import sqlite3
from contextlib import contextmanager
import os

DB_PATH = os.getenv("DB_PATH", "store_intelligence.db")


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY,
            store_id TEXT NOT NULL,
            camera_id TEXT,
            visitor_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            zone_id TEXT,
            dwell_ms INTEGER DEFAULT 0,
            is_staff INTEGER DEFAULT 0,
            confidence REAL DEFAULT 1.0,
            queue_depth INTEGER,
            sku_zone TEXT,
            session_seq INTEGER,
            ingested_at TEXT DEFAULT (datetime('now'))
        );
        CREATE INDEX IF NOT EXISTS idx_store_time ON events(store_id, timestamp);
        CREATE INDEX IF NOT EXISTS idx_visitor ON events(visitor_id);
        CREATE INDEX IF NOT EXISTS idx_event_type ON events(event_type);
        """)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
