"""
Performance Analysis Agent: computes variances, aggregates KPIs, identifies drivers.
"""
from typing import List, Dict, Any, Optional
from datetime import date, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.manufacturing_kpi import ManufacturingKPI
from app.utils.logger import get_logger

logger = get_logger("kpi_analysis_service")


def _safe_div(a: Optional[float], b: Optional[float]) -> Optional[float]:
    try:
        if a is None or b is None or b == 0:
            return None
        return float(a) / float(b)
    except Exception:
        return None


def _sum(rows, attr):
    vals = [getattr(r, attr) for r in rows if getattr(r, attr) is not None]
    return sum(vals) if vals else 0.0


def _avg(rows, attr):
    vals = [getattr(r, attr) for r in rows if getattr(r, attr) is not None]
    return (sum(vals) / len(vals)) if vals else None


def query_kpis(
    db: Session,
    plant: Optional[str] = None,
    period_type: Optional[str] = None,
    start: Optional[date] = None,
    end: Optional[date] = None,
    line: Optional[str] = None,
    shift: Optional[str] = None,
) -> List[ManufacturingKPI]:
    q = db.query(ManufacturingKPI)
    conds = []
    if plant:
        conds.append(ManufacturingKPI.plant == plant)
    if period_type:
        conds.append(ManufacturingKPI.period_type == period_type)
    if line:
        conds.append(ManufacturingKPI.line == line)
    if shift:
        conds.append(ManufacturingKPI.shift == shift)
    if start:
        conds.append(ManufacturingKPI.metric_date >= start)
    if end:
        conds.append(ManufacturingKPI.metric_date <= end)
    if conds:
        q = q.filter(and_(*conds))
    return q.order_by(ManufacturingKPI.metric_date.asc()).all()


def compute_kpi_scorecard(rows: List[ManufacturingKPI]) -> Dict[str, Any]:
    """Aggregate KPIs over the supplied rows."""
    if not rows:
        return {
            "row_count": 0,
            "production_volume": 0,
            "target_volume": 0,
            "production_variance": 0,
            "production_variance_pct": None,
            "scrap_quantity": 0,
            "scrap_percent_avg": None,
            "oee_avg": None,
            "downtime_minutes_total": 0,
            "mtbf_avg": None,
            "mttr_avg": None,
            "copq_total": 0,
            "expense_actual": 0,
            "expense_budget": 0,
            "expense_variance": 0,
            "expense_variance_pct": None,
        }

    production = _sum(rows, "production_volume")
    target = _sum(rows, "target_volume")
    scrap_qty = _sum(rows, "scrap_quantity")
    scrap_pct = _avg(rows, "scrap_percent")
    oee = _avg(rows, "oee")
    dt = _sum(rows, "downtime_minutes")
    mtbf = _avg(rows, "mtbf")
    mttr = _avg(rows, "mttr")
    copq = _sum(rows, "copq")
    exp_act = _sum(rows, "expense_actual")
    exp_bud = _sum(rows, "expense_budget")

    prod_var = production - target if target else 0
    prod_var_pct = (_safe_div(prod_var, target) or 0) * 100 if target else None

    exp_var = exp_act - exp_bud if exp_bud else 0
    exp_var_pct = (_safe_div(exp_var, exp_bud) or 0) * 100 if exp_bud else None

    return {
        "row_count": len(rows),
        "production_volume": round(production, 2),
        "target_volume": round(target, 2),
        "production_variance": round(prod_var, 2),
        "production_variance_pct": round(prod_var_pct, 2) if prod_var_pct is not None else None,
        "scrap_quantity": round(scrap_qty, 2),
        "scrap_percent_avg": round(scrap_pct, 2) if scrap_pct is not None else None,
        "oee_avg": round(oee, 2) if oee is not None else None,
        "downtime_minutes_total": round(dt, 2),
        "mtbf_avg": round(mtbf, 2) if mtbf is not None else None,
        "mttr_avg": round(mttr, 2) if mttr is not None else None,
        "copq_total": round(copq, 2),
        "expense_actual": round(exp_act, 2),
        "expense_budget": round(exp_bud, 2),
        "expense_variance": round(exp_var, 2),
        "expense_variance_pct": round(exp_var_pct, 2) if exp_var_pct is not None else None,
    }


def compute_previous_period(period_start: date, period_end: date) -> (date, date):
    """Compute the immediately preceding period of the same length."""
    delta = (period_end - period_start).days + 1
    prev_end = period_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=delta - 1)
    return prev_start, prev_end


def compute_period_over_period(current: Dict[str, Any], previous: Dict[str, Any]) -> Dict[str, Any]:
    """Compute % movement vs previous period for each comparable KPI."""
    metrics = [
        "production_volume", "scrap_percent_avg", "oee_avg",
        "downtime_minutes_total", "copq_total", "expense_actual",
    ]
    out = {}
    for m in metrics:
        c = current.get(m)
        p = previous.get(m)
        if c is None or p is None or p == 0:
            out[m] = {"current": c, "previous": p, "delta": None, "delta_pct": None}
        else:
            delta = c - p
            out[m] = {
                "current": round(c, 2),
                "previous": round(p, 2),
                "delta": round(delta, 2),
                "delta_pct": round((delta / p) * 100, 2),
            }
    return out


def identify_drivers(rows: List[ManufacturingKPI]) -> List[Dict[str, Any]]:
    """Group by line and identify the top contributors to scrap, downtime, COPQ."""
    if not rows:
        return []
    by_line: Dict[str, Dict[str, float]] = {}
    for r in rows:
        key = r.line or "Unknown"
        if key not in by_line:
            by_line[key] = {"scrap_quantity": 0, "downtime_minutes": 0, "copq": 0, "production_volume": 0}
        for k in by_line[key]:
            v = getattr(r, k, None)
            if v is not None:
                by_line[key][k] += float(v)

    drivers = []
    # Top scrap
    sorted_scrap = sorted(by_line.items(), key=lambda kv: kv[1]["scrap_quantity"], reverse=True)
    if sorted_scrap and sorted_scrap[0][1]["scrap_quantity"] > 0:
        line, stats = sorted_scrap[0]
        drivers.append({
            "category": "scrap",
            "line": line,
            "value": round(stats["scrap_quantity"], 2),
            "note": f"Line {line} contributed the highest scrap of {round(stats['scrap_quantity'], 2)} units.",
        })

    # Top downtime
    sorted_dt = sorted(by_line.items(), key=lambda kv: kv[1]["downtime_minutes"], reverse=True)
    if sorted_dt and sorted_dt[0][1]["downtime_minutes"] > 0:
        line, stats = sorted_dt[0]
        drivers.append({
            "category": "downtime",
            "line": line,
            "value": round(stats["downtime_minutes"], 2),
            "note": f"Line {line} accumulated the highest downtime of {round(stats['downtime_minutes'], 2)} minutes.",
        })

    # Top COPQ
    sorted_copq = sorted(by_line.items(), key=lambda kv: kv[1]["copq"], reverse=True)
    if sorted_copq and sorted_copq[0][1]["copq"] > 0:
        line, stats = sorted_copq[0]
        drivers.append({
            "category": "copq",
            "line": line,
            "value": round(stats["copq"], 2),
            "note": f"Line {line} carried the highest COPQ of {round(stats['copq'], 2)}.",
        })

    return drivers
