"""
Anomaly Detection Agent: rule-based + statistical (z-score / IQR).
"""
from typing import List, Dict, Any
import statistics
from app.models.manufacturing_kpi import ManufacturingKPI
from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("anomaly_detection_service")


def _zscore_outliers(values: List[float], threshold: float = 2.5) -> List[int]:
    if len(values) < 4:
        return []
    try:
        mu = statistics.mean(values)
        sd = statistics.pstdev(values)
        if sd == 0:
            return []
        return [i for i, v in enumerate(values) if abs((v - mu) / sd) > threshold]
    except Exception:
        return []


def _iqr_outliers(values: List[float]) -> List[int]:
    if len(values) < 4:
        return []
    try:
        sorted_v = sorted(values)
        q1 = statistics.quantiles(sorted_v, n=4)[0]
        q3 = statistics.quantiles(sorted_v, n=4)[2]
        iqr = q3 - q1
        lo = q1 - 1.5 * iqr
        hi = q3 + 1.5 * iqr
        return [i for i, v in enumerate(values) if v < lo or v > hi]
    except Exception:
        return []


def detect_anomalies(rows: List[ManufacturingKPI]) -> List[Dict[str, Any]]:
    """Apply rule-based and statistical anomaly detection."""
    anomalies: List[Dict[str, Any]] = []
    if not rows:
        return anomalies

    # ---- Rule-based, per row ----
    for r in rows:
        if r.scrap_percent is not None and r.scrap_percent > settings.SCRAP_THRESHOLD_PCT:
            anomalies.append({
                "type": "scrap_high",
                "severity": "high" if r.scrap_percent > settings.SCRAP_THRESHOLD_PCT * 1.5 else "medium",
                "line": r.line,
                "shift": r.shift,
                "date": str(r.metric_date),
                "metric": "scrap_percent",
                "value": r.scrap_percent,
                "threshold": settings.SCRAP_THRESHOLD_PCT,
                "message": f"Scrap {r.scrap_percent}% exceeds threshold of {settings.SCRAP_THRESHOLD_PCT}% on line {r.line}.",
            })

        if r.oee is not None and r.oee < settings.OEE_TARGET:
            anomalies.append({
                "type": "oee_below_target",
                "severity": "high" if r.oee < settings.OEE_TARGET * 0.9 else "medium",
                "line": r.line,
                "shift": r.shift,
                "date": str(r.metric_date),
                "metric": "oee",
                "value": r.oee,
                "threshold": settings.OEE_TARGET,
                "message": f"OEE {r.oee}% below target of {settings.OEE_TARGET}% on line {r.line}.",
            })

        if r.downtime_minutes is not None and r.downtime_minutes > settings.DOWNTIME_HIGH_MIN:
            anomalies.append({
                "type": "downtime_high",
                "severity": "medium",
                "line": r.line,
                "shift": r.shift,
                "date": str(r.metric_date),
                "metric": "downtime_minutes",
                "value": r.downtime_minutes,
                "threshold": settings.DOWNTIME_HIGH_MIN,
                "message": f"Downtime {r.downtime_minutes} min exceeds {settings.DOWNTIME_HIGH_MIN} min on line {r.line}. Reason: {r.downtime_reason or 'n/a'}.",
            })

        if r.expense_actual is not None and r.expense_budget is not None and r.expense_budget > 0:
            var_pct = ((r.expense_actual - r.expense_budget) / r.expense_budget) * 100
            if var_pct > settings.EXPENSE_VARIANCE_PCT:
                anomalies.append({
                    "type": "expense_overrun",
                    "severity": "medium",
                    "line": r.line,
                    "shift": r.shift,
                    "date": str(r.metric_date),
                    "metric": "expense",
                    "value": round(var_pct, 2),
                    "threshold": settings.EXPENSE_VARIANCE_PCT,
                    "message": f"Expense variance {round(var_pct,2)}% above budget on line {r.line}.",
                })

        if (r.production_volume is not None and r.target_volume is not None and r.target_volume > 0):
            pv_pct = ((r.production_volume - r.target_volume) / r.target_volume) * 100
            if pv_pct < settings.PRODUCTION_VARIANCE_PCT:
                anomalies.append({
                    "type": "production_below_target",
                    "severity": "high" if pv_pct < settings.PRODUCTION_VARIANCE_PCT * 2 else "medium",
                    "line": r.line,
                    "shift": r.shift,
                    "date": str(r.metric_date),
                    "metric": "production_volume",
                    "value": round(pv_pct, 2),
                    "threshold": settings.PRODUCTION_VARIANCE_PCT,
                    "message": f"Production was {round(pv_pct,2)}% vs target on line {r.line}.",
                })

    # ---- Statistical anomalies (z-score + IQR) on aggregated series ----
    for metric in ["scrap_percent", "oee", "downtime_minutes", "copq"]:
        series = [getattr(r, metric) for r in rows if getattr(r, metric) is not None]
        if len(series) < 4:
            continue
        z_idx = set(_zscore_outliers(series))
        iqr_idx = set(_iqr_outliers(series))
        flagged = z_idx | iqr_idx
        # Map back to row indices that contributed
        non_null_rows = [r for r in rows if getattr(r, metric) is not None]
        for i in flagged:
            r = non_null_rows[i]
            anomalies.append({
                "type": f"statistical_outlier_{metric}",
                "severity": "low",
                "line": r.line,
                "shift": r.shift,
                "date": str(r.metric_date),
                "metric": metric,
                "value": getattr(r, metric),
                "threshold": "z-score>2.5 or IQR fence",
                "message": f"Statistical outlier in {metric} on line {r.line} ({getattr(r, metric)}).",
            })

    return anomalies
