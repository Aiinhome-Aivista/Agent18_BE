"""Pydantic schemas for KPI endpoints."""
from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel


class KPIRecord(BaseModel):
    id: int
    plant: Optional[str] = None
    department: Optional[str] = None
    line: Optional[str] = None
    shift: Optional[str] = None
    metric_date: Optional[date] = None
    period_type: Optional[str] = None
    production_volume: Optional[float] = None
    target_volume: Optional[float] = None
    scrap_quantity: Optional[float] = None
    scrap_percent: Optional[float] = None
    oee: Optional[float] = None
    downtime_minutes: Optional[float] = None
    downtime_reason: Optional[str] = None
    mtbf: Optional[float] = None
    mttr: Optional[float] = None
    copq: Optional[float] = None
    expense_actual: Optional[float] = None
    expense_budget: Optional[float] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class KPIListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[KPIRecord]


class UploadResponse(BaseModel):
    success: bool
    file_id: int
    filename: str
    rows_parsed: int
    message: str
