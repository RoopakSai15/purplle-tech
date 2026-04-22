from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class EventMetaData(BaseModel):
    queue_depth: Optional[int] = None
    sku_zone: Optional[str] = None
    session_seq: Optional[int] = None


class StoreEvent(BaseModel):
    event_id: str
    store_id: str
    camera_id: Optional[str] = None
    visitor_id: str
    event_type: str
    timestamp: str
    zone_id: Optional[str] = None
    dwell_ms: int = 0
    is_staff: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    metadata: Optional[EventMetaData] = None


class IngestRequest(BaseModel):
    events: List[StoreEvent]


class IngestResponse(BaseModel):
    accepted: int
    duplicates: int
    errors: int
    error_details: List[str] = []
