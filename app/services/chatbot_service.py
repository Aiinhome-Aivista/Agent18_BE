"""
Chatbot Agent: answers questions over stored KPI data, narratives, and definitions
using RAG with grounded sources. Prevents hallucinations.
"""
import json
from typing import Optional, List, Dict, Any
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.models.manufacturing_kpi import ManufacturingKPI
from app.models.performance_report import PerformanceReport
from app.services.vector_store_service import retrieve_context
from app.services.llm_service import call_llm
from app.services.kpi_analysis_service import compute_kpi_scorecard
from app.utils.logger import get_logger

logger = get_logger("chatbot_service")

MAX_ITER = 2  # max retrieval/refinement passes


def _fetch_recent_kpis(db: Session, plant: Optional[str], period_type: Optional[str],
                      limit_rows: int = 200) -> List[ManufacturingKPI]:
    q = db.query(ManufacturingKPI)
    if plant:
        q = q.filter(ManufacturingKPI.plant == plant)
    if period_type:
        q = q.filter(ManufacturingKPI.period_type == period_type)
    q = q.order_by(ManufacturingKPI.metric_date.desc()).limit(limit_rows)
    return list(reversed(q.all()))


def _summarize_kpis(rows: List[ManufacturingKPI]) -> str:
    if not rows:
        return "No KPI rows found in scope."
    sc = compute_kpi_scorecard(rows)
    dates = [r.metric_date for r in rows if r.metric_date]
    rng = f"{min(dates)} → {max(dates)}" if dates else "n/a"
    lines = [f"Date range: {rng}"]
    for k, v in sc.items():
        lines.append(f"{k}: {v}")
    return "\n".join(lines)


def _fetch_recent_report_summaries(db: Session, plant: Optional[str], n: int = 3) -> List[Dict[str, Any]]:
    q = db.query(PerformanceReport)
    if plant:
        q = q.filter(PerformanceReport.plant == plant)
    q = q.order_by(PerformanceReport.created_at.desc()).limit(n)
    return [
        {
            "report_id": r.id,
            "plant": r.plant,
            "period_type": r.period_type,
            "period_start": str(r.period_start) if r.period_start else None,
            "period_end": str(r.period_end) if r.period_end else None,
            "executive_summary": r.executive_summary or "",
        }
        for r in q.all()
    ]


def answer_question(
    question: str,
    plant: Optional[str],
    period_type: Optional[str],
    db: Session,
) -> Dict[str, Any]:
    # 1. Retrieve from vector store
    chunks = retrieve_context(question, plant=plant, period_type=period_type, n=5)

    # 2. Fetch grounded KPI data from MySQL
    rows = _fetch_recent_kpis(db, plant, period_type)
    kpi_summary = _summarize_kpis(rows)

    # 3. Fetch most recent report summaries for the plant
    recent_reports = _fetch_recent_report_summaries(db, plant)

    sources: List[Dict[str, Any]] = []
    chunks_text_blocks: List[str] = []
    for c in chunks:
        sources.append({
            "id": c.get("id"),
            "type": (c.get("metadata") or {}).get("type", "unknown"),
            "metadata": c.get("metadata") or {},
            "snippet": (c.get("text") or "")[:300],
        })
        chunks_text_blocks.append(f"[{(c.get('metadata') or {}).get('type','ctx')}] {c.get('text')}")
    for rr in recent_reports:
        sources.append({"id": f"report_{rr['report_id']}", "type": "report", "metadata": rr,
                        "snippet": (rr.get("executive_summary") or "")[:300]})

    facts_block = (
        f"USER QUESTION: {question}\n\n"
        f"SCOPE: plant={plant or 'ALL'}, period_type={period_type or 'ALL'}\n\n"
        f"AGGREGATED KPI FACTS (computed from MySQL):\n{kpi_summary}\n\n"
        f"RETRIEVED CONTEXT (ChromaDB):\n" + ("\n---\n".join(chunks_text_blocks) or "(none)") + "\n\n"
        f"RECENT REPORT SUMMARIES:\n" + json.dumps(recent_reports, default=str, indent=2)
    )

    prompt = (
        "Answer the user's question about manufacturing performance using ONLY the facts and context below. "
        "If the answer is not supported by the facts, reply: 'Data is not available for this question.' "
        "Do not invent KPIs. Cite which source(s) you used (e.g., 'KPI facts', 'narrative report N', or 'glossary').\n\n"
        f"{facts_block}\n\n"
        "Provide a concise, leadership-friendly answer in 4-8 sentences."
    )

    answer = call_llm(prompt)
    return {"answer": answer.strip(), "sources": sources}
