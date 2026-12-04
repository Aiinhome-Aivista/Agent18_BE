"""Report generation, listing, retrieval, and downloads."""
import os
import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.performance_report import PerformanceReport
from app.services.orchestrator_service import generate_report
from app.schemas.report_schema import (
    ReportGenerateRequest, ReportGenerateResponse,
    ReportListResponse, ReportListItem,
    ReportDetailResponse,
)
from app.utils.logger import get_logger

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])
logger = get_logger("report_router")


@router.post("/generate", response_model=ReportGenerateResponse)
def generate(req: ReportGenerateRequest, db: Session = Depends(get_db)):
    if req.period_end < req.period_start:
        raise HTTPException(status_code=400, detail="period_end must be >= period_start.")
    result = generate_report(req.plant, req.period_type, req.period_start, req.period_end, db)
    if not result.get("success"):
        # 200 with success=False is also acceptable, but signal client clearly:
        raise HTTPException(status_code=400, detail=result.get("message", "Generation failed"))
    return ReportGenerateResponse(**result)


@router.get("", response_model=ReportListResponse)
def list_reports(db: Session = Depends(get_db)):
    rows = (
        db.query(PerformanceReport)
        .order_by(PerformanceReport.created_at.desc())
        .all()
    )
    data = [
        ReportListItem(
            id=r.id, plant=r.plant, period_type=r.period_type,
            period_start=r.period_start, period_end=r.period_end,
            executive_summary=r.executive_summary,
            docx_url=f"/api/v1/reports/{r.id}/download/docx" if r.docx_path else None,
            pdf_url=f"/api/v1/reports/{r.id}/download/pdf" if r.pdf_path else None,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return ReportListResponse(success=True, count=len(data), data=data)


@router.get("/{report_id}", response_model=ReportDetailResponse)
def get_report(report_id: int, db: Session = Depends(get_db)):
    r = db.query(PerformanceReport).filter(PerformanceReport.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    return ReportDetailResponse(
        report_id=r.id, plant=r.plant, period_type=r.period_type,
        period_start=r.period_start, period_end=r.period_end,
        executive_summary=r.executive_summary, full_narrative=r.full_narrative,
        kpi_scorecard=json.loads(r.kpi_scorecard_json) if r.kpi_scorecard_json else None,
        anomalies=json.loads(r.anomalies_json) if r.anomalies_json else None,
        drivers=json.loads(r.drivers_json) if r.drivers_json else None,
        recommendations=json.loads(r.recommendations_json) if r.recommendations_json else None,
        docx_url=f"/api/v1/reports/{r.id}/download/docx" if r.docx_path else None,
        pdf_url=f"/api/v1/reports/{r.id}/download/pdf" if r.pdf_path else None,
        created_at=r.created_at,
    )


@router.get("/{report_id}/download/docx")
def download_docx(report_id: int, db: Session = Depends(get_db)):
    r = db.query(PerformanceReport).filter(PerformanceReport.id == report_id).first()
    if not r or not r.docx_path or not os.path.exists(r.docx_path):
        raise HTTPException(status_code=404, detail="DOCX file not found.")
    return FileResponse(
        r.docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=os.path.basename(r.docx_path),
    )


@router.get("/{report_id}/download/pdf")
def download_pdf(report_id: int, db: Session = Depends(get_db)):
    r = db.query(PerformanceReport).filter(PerformanceReport.id == report_id).first()
    if not r or not r.pdf_path or not os.path.exists(r.pdf_path):
        raise HTTPException(status_code=404, detail="PDF file not found.")
    return FileResponse(
        r.pdf_path,
        media_type="application/pdf",
        filename=os.path.basename(r.pdf_path),
    )
