"""GET /api/v1/kpis with filters."""
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.kpi_analysis_service import query_kpis
from app.schemas.kpi_schema import KPIListResponse, KPIRecord

router = APIRouter(prefix="/api/v1/kpis", tags=["kpis"])


@router.get("", response_model=KPIListResponse)
def list_kpis(
    plant: Optional[str] = Query(None),
    line: Optional[str] = Query(None),
    shift: Optional[str] = Query(None),
    period_type: Optional[str] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    limit: int = Query(500, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    rows = query_kpis(
        db, plant=plant, period_type=period_type,
        start=start_date, end=end_date, line=line, shift=shift,
    )
    rows = rows[:limit]
    data = [KPIRecord.model_validate(r) for r in rows]
    return KPIListResponse(success=True, count=len(data), data=data)
