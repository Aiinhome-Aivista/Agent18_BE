"""Pydantic schemas for report endpoints."""
from datetime import date, datetime
from typing import Optional, List, Any, Dict
from pydantic import BaseModel


class ReportGenerateRequest(BaseModel):
    plant: str
    period_type: str  # daily / weekly / monthly
    period_start: date
    period_end: date


class ReportGenerateResponse(BaseModel):
    success: bool
    report_id: int
    plant: Optional[str] = None
    period_type: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    executive_summary: Optional[str] = None
    kpi_scorecard: Optional[Dict[str, Any]] = None
    anomalies: Optional[List[Dict[str, Any]]] = None
    drivers: Optional[List[Dict[str, Any]]] = None
    recommendations: Optional[List[str]] = None
    docx_url: Optional[str] = None
    pdf_url: Optional[str] = None
    created_at: Optional[datetime] = None
    message: Optional[str] = None


class ReportListItem(BaseModel):
    id: int
    plant: Optional[str] = None
    period_type: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    executive_summary: Optional[str] = None
    docx_url: Optional[str] = None
    pdf_url: Optional[str] = None
    created_at: Optional[datetime] = None


class ReportListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[ReportListItem]


class ReportDetailResponse(BaseModel):
    success: bool = True
    report_id: int
    plant: Optional[str] = None
    period_type: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    executive_summary: Optional[str] = None
    full_narrative: Optional[str] = None
    kpi_scorecard: Optional[Dict[str, Any]] = None
    anomalies: Optional[List[Dict[str, Any]]] = None
    drivers: Optional[List[Dict[str, Any]]] = None
    recommendations: Optional[List[str]] = None
    docx_url: Optional[str] = None
    pdf_url: Optional[str] = None
    created_at: Optional[datetime] = None
