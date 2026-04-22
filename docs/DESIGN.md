# Store Intelligence API — Architecture Design

> Word count: ~400 words

## Overview

This system converts raw CCTV footage of a physical retail store into a live analytics API. The pipeline has two stages: an offline detection layer run on Google Colab (GPU-accelerated), and a production REST API that ingests structured events and serves real-time store metrics.

## System Diagram

```
CCTV Clips (MP4)
      │
      ▼
[Detection Layer — Google Colab]
  YOLOv8n  →  ByteTrack  →  Re-ID (IoU trajectory)
  Staff heuristic classifier
  Event schema builder
      │
      ▼
  events.jsonl  (downloaded locally)
      │
      ▼
[Ingestion — POST /events/ingest]
  Pydantic schema validation
  Deduplication by event_id (SQLite UNIQUE constraint)
  Partial success on malformed events
      │
      ▼
[SQLite store]
      │
      ▼
[Analytics Layer]
  /metrics   → visitor count, conversion rate, dwell per zone
  /funnel    → entry → zone → billing → purchase drop-off
  /heatmap   → zone frequency normalised 0–100
  /anomalies → queue spike, dead zone, conversion drop
  /health    → feed staleness per store
```

## Dataset Limitations

The dataset provided contained 5 short clips (~2.5 minutes each) with no accompanying `store_layout.json`, `pos_transactions.csv`, or `assertions.py`. As a result:

- Zone definitions were inferred manually from visual inspection of each clip
- POS-based conversion rate uses billing zone presence as a proxy (no transaction data available)
- The purchase stage of the funnel is explicitly marked unavailable in API responses
- All affected endpoints include a `data_note` field to surface this transparently

This is intentional engineering practice — surfacing data gaps in the API response is better than silently returning misleading metrics.

## Component Decisions

### Detection Layer
YOLOv8n with ByteTrack tracking, run on Colab T4 GPU. Nano model chosen for inference speed on free-tier hardware. ByteTrack is built into Ultralytics — no separate Re-ID model needed at this scale.

### Re-ID
Bounding box IoU trajectory matching. When a track_id disappears and reappears, the system checks IoU overlap with recently exited visitors within a 30-second window. Matches above 0.3 IoU threshold are assigned the original visitor_id and emit a REENTRY event.

### Staff Detection
Heuristic-based: BACKROOM zone → always staff. BILLING zone with >60s dwell → likely staff. MAIN_FLOOR with >90s continuous dwell → likely staff. Confidence values reflect heuristic certainty rather than model output.

### API Storage
SQLite with indexed queries on (store_id, timestamp), visitor_id, and event_type. Chosen over PostgreSQL to eliminate Docker complexity for a single-node deployment. Write lock contention would be the first bottleneck at scale — PostgreSQL or TimescaleDB would replace this in production.

### Containerisation
Single-service Docker Compose. API starts with `docker compose up`, initialises the DB on first boot via FastAPI lifespan hook, and is immediately ready to ingest events.

## AI-Assisted Decisions

**1. Event schema — flat vs nested**
I asked Claude whether to store the full event schema flat in SQLite or use a JSON metadata column. It recommended keeping top-level fields flat for SQL query performance and nesting only rarely-accessed fields (queue_depth, sku_zone, session_seq) in a metadata object. I agreed — this made zone dwell aggregations and staff filtering significantly cleaner in SQL without JSON extraction functions.

**2. Staff detection approach**
I asked Claude whether to train a uniform classifier or use a heuristic given the dataset size and time constraints. It recommended the heuristic approach, noting that a production system would use an OSNet Re-ID model trained on labelled uniform data. I agreed with this reasoning and documented the limitation explicitly in CHOICES.md and in the API data_note fields.

**3. Re-entry detection method**
Claude initially suggested using cosine similarity on appearance embeddings (torchreid / OSNet) for Re-ID. I overrode this in favour of IoU-based bounding box trajectory matching — simpler, faster, and more defensible given the short clip lengths where appearance embeddings would provide minimal advantage over spatial proximity. The tradeoff is lower Re-ID accuracy when two different people enter from the same direction within the reentry window.
