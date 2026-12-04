"""
Orchestrator Agent: drives the full report-generation flow.
Sequence: Intake (already done by upload) → Analyze → Detect Anomalies →
Generate Narrative → Build Reports → Persist → Return Response.
"""
import json
from datetime import date
from typing import Dict, Any
from sqlalchemy.orm import Session

from app.models.performance_report import PerformanceReport
from app.models.audit_log import AgentAuditLog
from app.services import kpi_analysis_service as kpi_svc
from app.services import anomaly_detection_service as ad_svc
from app.services import narrative_generator_service as narr_svc
from app.services import report_generator_service as rg_svc
from app.services import vector_store_service as vs_svc
from app.utils.logger import get_logger

logger = get_logger("orchestrator")

MAX_RETRIES = 2


def _audit(db: Session, agent: str, action: str, inp: Dict[str, Any], out: Dict[str, Any] = None,
           status: str = "success", err: str = None) -> None:
    log = AgentAuditLog(
        agent_name=agent,
        action=action,
        input_json=json.dumps(inp, default=str)[:60000] if inp else None,
        output_json=json.dumps(out, default=str)[:60000] if out else None,
        status=status,
        error_message=err,
    )
    db.add(log)
    db.commit()


def generate_report(
    plant: str,
    period_type: str,
    period_start: date,
    period_end: date,
    db: Session,
) -> Dict[str, Any]:
    request = {
        "plant": plant,
        "period_type": period_type,
        "period_start": str(period_start),
        "period_end": str(period_end),
    }
    _audit(db, "Orchestrator", "start", request)

    # Step 1: Fetch & analyze
    try:
        rows = kpi_svc.query_kpis(
            db, plant=plant, period_type=period_type,
            start=period_start, end=period_end,
        )
        if not rows:
            msg = (
                f"No KPI data found for plant='{plant}', period_type='{period_type}', "
                f"{period_start} → {period_end}. Upload data first."
            )
            _audit(db, "PerformanceAnalysisAgent", "no_data", request, {"message": msg}, "warning")
            return {"success": False, "report_id": None, "message": msg}

        scorecard = kpi_svc.compute_kpi_scorecard(rows)

        # Period-over-period
        prev_start, prev_end = kpi_svc.compute_previous_period(period_start, period_end)
        prev_rows = kpi_svc.query_kpis(
            db, plant=plant, period_type=period_type,
            start=prev_start, end=prev_end,
        )
        prev_score = kpi_svc.compute_kpi_scorecard(prev_rows) if prev_rows else {}
        pop = kpi_svc.compute_period_over_period(scorecard, prev_score) if prev_rows else {}

        drivers = kpi_svc.identify_drivers(rows)
        _audit(db, "PerformanceAnalysisAgent", "analyze", request,
               {"scorecard": scorecard, "drivers_count": len(drivers)})
    except Exception as e:
        logger.error(f"Analysis step failed: {e}")
        _audit(db, "PerformanceAnalysisAgent", "analyze", request, status="failed", err=str(e))
        return {"success": False, "report_id": None, "message": f"Analysis failed: {e}"}

    # Step 2: Anomaly detection
    try:
        anomalies = ad_svc.detect_anomalies(rows)
        _audit(db, "AnomalyDetectionAgent", "detect", request, {"count": len(anomalies)})
    except Exception as e:
        logger.error(f"Anomaly step failed: {e}")
        anomalies = []
        _audit(db, "AnomalyDetectionAgent", "detect", request, status="failed", err=str(e))

    # Step 3: Retrieve context (RAG)
    try:
        retrieved = vs_svc.retrieve_context(
            query=f"{plant} performance {period_type}", plant=plant, n=4
        )
        ctx_text = "\n---\n".join(
            [f"[{(c.get('metadata') or {}).get('type','ctx')}] {c.get('text','')}" for c in retrieved]
        )
    except Exception as e:
        logger.warning(f"RAG context fetch failed (non-fatal): {e}")
        ctx_text = ""

    # Step 4: Narrative (LLM, with retries)
    sections = None
    last_err = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            sections = narr_svc.generate_narrative(
                plant=plant,
                period_type=period_type,
                period_start=str(period_start),
                period_end=str(period_end),
                scorecard=scorecard,
                pop=pop,
                anomalies=anomalies,
                drivers=drivers,
                retrieved_context=ctx_text,
            )
            _audit(db, "NarrativeGeneratorAgent", f"generate_attempt_{attempt+1}", request,
                   {"sections": list(sections.keys())})
            break
        except Exception as e:
            last_err = str(e)
            logger.warning(f"Narrative attempt {attempt+1} failed: {e}")
            _audit(db, "NarrativeGeneratorAgent", f"generate_attempt_{attempt+1}",
                   request, status="failed", err=str(e))
    if sections is None:
        return {"success": False, "report_id": None, "message": f"Narrative failed: {last_err}"}

    recommendations = narr_svc.extract_recommendations(sections)

    # Step 5: Build reports
    try:
        docx_path = rg_svc.build_docx(plant, period_type, str(period_start), str(period_end),
                                       sections, scorecard, anomalies, drivers)
        pdf_path = rg_svc.build_pdf(plant, period_type, str(period_start), str(period_end),
                                     sections, scorecard, anomalies, drivers)
        _audit(db, "ReportGeneratorAgent", "build", request,
               {"docx": docx_path, "pdf": pdf_path})
    except Exception as e:
        logger.error(f"Report build failed: {e}")
        _audit(db, "ReportGeneratorAgent", "build", request, status="failed", err=str(e))
        return {"success": False, "report_id": None, "message": f"Report build failed: {e}"}

    # Step 6: Persist
    try:
        rec = PerformanceReport(
            plant=plant,
            period_type=period_type,
            period_start=period_start,
            period_end=period_end,
            executive_summary=sections.get("executive_summary", ""),
            full_narrative=sections.get("full_narrative", ""),
            kpi_scorecard_json=json.dumps(scorecard, default=str),
            anomalies_json=json.dumps(anomalies, default=str),
            drivers_json=json.dumps(drivers, default=str),
            recommendations_json=json.dumps(recommendations, default=str),
            docx_path=docx_path,
            pdf_path=pdf_path,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
    except Exception as e:
        logger.error(f"Persist failed: {e}")
        _audit(db, "Orchestrator", "persist", request, status="failed", err=str(e))
        return {"success": False, "report_id": None, "message": f"Persist failed: {e}"}

    # Step 7: Index narrative into vector store (best-effort)
    try:
        vs_svc.add_narrative_document(
            report_id=rec.id,
            plant=plant,
            period_type=period_type,
            text=sections.get("full_narrative", "")[:6000],
            metadata={"period_start": str(period_start), "period_end": str(period_end)},
        )
        vs_svc.add_kpi_summary(
            plant=plant,
            period_type=period_type,
            summary_text=f"Plant {plant} {period_type} {period_start}-{period_end}: "
                         + json.dumps(scorecard, default=str),
            scope_id=f"{rec.id}",
        )
    except Exception as e:
        logger.warning(f"Vector index step failed (non-fatal): {e}")

    _audit(db, "Orchestrator", "complete", request, {"report_id": rec.id})

    return {
        "success": True,
        "report_id": rec.id,
        "plant": plant,
        "period_type": period_type,
        "period_start": period_start,
        "period_end": period_end,
        "executive_summary": sections.get("executive_summary", ""),
        "kpi_scorecard": scorecard,
        "anomalies": anomalies,
        "drivers": drivers,
        "recommendations": recommendations,
        "docx_url": f"/api/v1/reports/{rec.id}/download/docx",
        "pdf_url": f"/api/v1/reports/{rec.id}/download/pdf",
        "created_at": rec.created_at,
        "message": "Report generated successfully.",
    }
