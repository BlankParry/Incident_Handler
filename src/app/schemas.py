from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class IncidentCreate(BaseModel):
    title: str
    policy_id: int

class IncidentResponse(BaseModel):
    id: int
    title: str
    status: str
    current_assignee_id: Optional[int]
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    current_level: int = 1

    class Config:
        from_attributes = True

class MetricsResponse(BaseModel):
    mtta_seconds: Optional[float]  # Mean Time to Acknowledge in seconds
    mttr_seconds: Optional[float]  # Mean Time to Resolve in seconds
    mtta_formatted: Optional[str]  # Human-readable format
    mttr_formatted: Optional[str]  # Human-readable format
    total_acknowledged: int
    total_resolved: int