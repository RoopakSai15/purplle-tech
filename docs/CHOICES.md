# Architecture Decisions

> Word count: ~380 words

## Decision 1 — Detection Model: YOLOv8n + ByteTrack

**Options considered:** YOLOv8n (nano), YOLOv8s (small), RT-DETR, MediaPipe Pose

**What AI suggested:** Claude suggested YOLOv8s for better accuracy on partially occluded subjects, and flagged RT-DETR as a strong alternative for transformer-based detection quality on crowded scenes.

**What I chose and why:** YOLOv8n. The clips provided are short (~2.5 min each) and the detection pipeline runs on a free Colab T4 GPU. The nano model processes frames fast enough to remain near real-time, and accuracy on the relatively unoccluded subjects in these clips is sufficient. ByteTrack was chosen over DeepSORT because it is built directly into Ultralytics — zero additional model downloads or configuration, and it performs competitively on pedestrian tracking benchmarks.

**Acknowledged tradeoff:** YOLOv8n struggles more than YOLOv8s with partial occlusion and simultaneous group entries. In a production deployment I would upgrade to YOLOv8s or RT-DETR with a dedicated OSNet Re-ID model for better identity persistence across occlusions.

---

## Decision 2 — Event Schema Design: Flat Columns with Nested Metadata

**Options considered:** Fully flat schema (all fields as columns), nested JSON blob for all optional fields, per-event-type separate tables

**What AI suggested:** Flat top-level fields for frequently queried attributes, with a metadata object for optional per-event-type fields (queue_depth, sku_zone, session_seq). This keeps SQL aggregations clean while preserving extensibility for new event types.

**What I chose and why:** Followed the AI suggestion, but with one modification — I stored metadata fields as individual SQLite columns rather than a JSON blob. This allows direct SQL aggregation on queue_depth (e.g., MAX(queue_depth) for anomaly detection) without JSON extraction functions, which are slower and less readable. The schema from the instructions already anticipated this pattern, which validated the approach.

---

## Decision 3 — Storage Engine: SQLite over PostgreSQL

**Options considered:** SQLite, PostgreSQL, DuckDB (analytical queries)

**What AI suggested:** PostgreSQL for production-readiness, concurrent write performance, and native JSON column support. DuckDB was flagged as interesting for analytical workloads but immature for transactional ingest.

**What I chose and why:** SQLite. For a 48-hour take-home with a small, known dataset, SQLite eliminates an entire layer of Docker complexity — no separate DB container, no connection pooling configuration, no migration tooling. The DB file is created automatically on first boot and persists via a Docker volume mount.

**Acknowledged tradeoff:** SQLite's write lock becomes a bottleneck when multiple stores send concurrent events at high frequency. At 40 live stores, I would migrate to PostgreSQL (for concurrent writes) or TimescaleDB (for time-series aggregation performance). This is documented in DESIGN.md and would be the first production change I would make.
