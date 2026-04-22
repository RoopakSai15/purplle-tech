# Store Intelligence API

Retail foot traffic analytics from raw CCTV footage.
Detection pipeline (Colab) → structured events → live REST API.

## Quick Start

```bash
git clone <your-repo-url>
cd store-intelligence
docker compose up
```

API live at: http://localhost:8000  
Interactive docs: http://localhost:8000/docs

## Setup Without Docker

```bash
pip install -r requirements.txt
python -c "from app.database import init_db; init_db()"
uvicorn app.main:app --reload --port 8000
```

## Running the Detection Pipeline

The detection pipeline requires a GPU and runs on Google Colab.

1. Upload your clips to Google Drive under `MyDrive/purplle/`
2. Open `pipeline/detect_colab.ipynb` in Google Colab
3. Set runtime to GPU (Runtime → Change runtime type → T4 GPU)
4. Update clip paths in Cell 2 to match your filenames
5. Run all cells — exports `events.jsonl` to your Drive
6. Download `events.jsonl` and place it in the project root

## Ingesting Events

With the API running:

```bash
python pipeline/ingest_events.py --file events.jsonl --store STORE_MUM_001
```

Or use the shell script:

```bash
bash pipeline/run.sh
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/events/ingest` | POST | Ingest batch of events (max 500) |
| `/stores/{id}/metrics` | GET | Visitors, conversion rate, dwell per zone |
| `/stores/{id}/funnel` | GET | Entry → Zone → Billing → Purchase funnel |
| `/stores/{id}/heatmap` | GET | Zone visit frequency heatmap (normalised 0–100) |
| `/stores/{id}/anomalies` | GET | Active anomalies with severity + suggested action |
| `/health` | GET | Service health + feed staleness per store |

## Running Tests

```bash
pytest tests/ -v --tb=short
```

## Dataset Note

The dataset provided contained 5 short clips (~2.5 min each) with no accompanying
`store_layout.json`, `pos_transactions.csv`, or `assertions.py`. Zone definitions
were inferred from visual inspection. POS-based conversion is unavailable — billing
zone presence is used as a proxy. All affected API responses include a `data_note`
field to surface this transparently.

## Tech Stack

- **Detection:** YOLOv8n + ByteTrack (Ultralytics)
- **API:** FastAPI + SQLite
- **Validation:** Pydantic v2
- **Container:** Docker Compose
- **Tests:** pytest + FastAPI TestClient
