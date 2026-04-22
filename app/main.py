import logging
import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from app.database import init_db
from app.models import IngestRequest, IngestResponse
from app.ingestion import ingest_events
from app.metrics import get_store_metrics
from app.funnel import get_store_funnel
from app.anomalies import get_anomalies
from app.health import get_health

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","message":%(message)s}',
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info('"Database initialised"')
    yield


app = FastAPI(title="Store Intelligence API", lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    trace_id = str(uuid.uuid4())[:8]
    start = time.time()
    response = await call_next(request)
    latency = round((time.time() - start) * 1000, 2)
    logger.info(
        f'{{"trace_id":"{trace_id}","endpoint":"{request.url.path}",'
        f'"method":"{request.method}","status":{response.status_code},'
        f'"latency_ms":{latency}}}'
    )
    return response


@app.post("/events/ingest", response_model=IngestResponse)
async def ingest(req: IngestRequest):
    if len(req.events) > 500:
        raise HTTPException(status_code=400, detail="Batch size exceeds 500 events")
    accepted, duplicates, errors, error_details = ingest_events(req.events)
    return IngestResponse(
        accepted=accepted,
        duplicates=duplicates,
        errors=errors,
        error_details=error_details,
    )


@app.get("/stores/{store_id}/metrics")
async def metrics(store_id: str):
    return get_store_metrics(store_id)


@app.get("/stores/{store_id}/funnel")
async def funnel(store_id: str):
    return get_store_funnel(store_id)


@app.get("/stores/{store_id}/heatmap")
async def heatmap(store_id: str):
    from app.database import get_conn

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT zone_id,
                   COUNT(DISTINCT visitor_id) as visit_freq,
                   AVG(dwell_ms) as avg_dwell
            FROM events
            WHERE store_id=? AND is_staff=0 AND zone_id IS NOT NULL
            GROUP BY zone_id
        """,
            (store_id,),
        ).fetchall()

    if not rows:
        return {"store_id": store_id, "heatmap": [], "data_confidence": "LOW"}

    max_freq = max(r["visit_freq"] for r in rows) or 1
    heatmap = []
    total_sessions = sum(r["visit_freq"] for r in rows)

    for row in rows:
        heatmap.append(
            {
                "zone_id": row["zone_id"],
                "visit_frequency": row["visit_freq"],
                "avg_dwell_ms": round(row["avg_dwell"] or 0),
                "normalised_score": round((row["visit_freq"] / max_freq) * 100),
            }
        )

    return {
        "store_id": store_id,
        "heatmap": heatmap,
        "data_confidence": "LOW" if total_sessions < 20 else "OK",
    }


@app.get("/stores/{store_id}/anomalies")
async def anomalies(store_id: str):
    return get_anomalies(store_id)


@app.get("/health")
async def health():
    return get_health()
