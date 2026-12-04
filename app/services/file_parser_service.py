"""
Data Intake Agent: parses uploaded CSV file, validates schema, stores rows.
"""
import os
import json
from datetime import datetime
import pandas as pd
from sqlalchemy.orm import Session

from app.models.uploaded_file import UploadedFile
from app.models.manufacturing_kpi import ManufacturingKPI
from app.models.audit_log import AgentAuditLog
from app.utils.logger import get_logger

logger = get_logger("file_parser_service")

EXPECTED_COLUMNS = [
    "plant", "line", "shift", "department",
    "production_volume", "target_volume",
    "scrap_quantity", "scrap_percent",
    "oee", "downtime_minutes", "downtime_reason",
    "mtbf", "mttr", "copq",
    "expense_actual", "expense_budget",
    "date", "period_type",
]


def _safe_float(v):
    try:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _safe_str(v):
    if v is None:
        return None
    try:
        if isinstance(v, float) and pd.isna(v):
            return None
    except Exception:
        pass
    s = str(v).strip()
    return s if s and s.lower() != "nan" else None


def _safe_date(v):
    if v is None:
        return None
    try:
        if isinstance(v, float) and pd.isna(v):
            return None
    except Exception:
        pass
    if isinstance(v, datetime):
        return v.date()
    try:
        return pd.to_datetime(v).date()
    except Exception:
        return None


def parse_and_store_csv(file_path: str, original_name: str, db: Session) -> dict:
    """Parse a CSV file and store rows into MySQL."""
    audit = AgentAuditLog(
        agent_name="DataIntakeAgent",
        action="parse_and_store_csv",
        input_json=json.dumps({"file": original_name}),
        status="started",
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    try:
        df = pd.read_csv(file_path)
        df.columns = [c.strip().lower() for c in df.columns]

        # Rename aliases to match expected validation schema
        rename_map = {}
        if "date" not in df.columns:
            for col in ["metric_date", "metric date", "metricdate", "timestamp", "time"]:
                if col in df.columns:
                    rename_map[col] = "date"
                    break
        if "plant" not in df.columns:
            for col in ["plant_name", "plant name", "plantname", "facility"]:
                if col in df.columns:
                    rename_map[col] = "plant"
                    break
        if rename_map:
            df.rename(columns=rename_map, inplace=True)

        # Schema validation - we need at least a few core columns
        present = set(df.columns)
        missing = [c for c in ["plant", "date"] if c not in present]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        # Record uploaded file
        uf = UploadedFile(
            filename=original_name,
            file_path=file_path,
            file_type="csv",
            uploaded_at=datetime.utcnow(),
            status="parsing",
        )
        db.add(uf)
        db.commit()
        db.refresh(uf)

        rows_inserted = 0
        for _, row in df.iterrows():
            kpi = ManufacturingKPI(
                file_id=uf.id,
                plant=_safe_str(row.get("plant")),
                department=_safe_str(row.get("department")),
                line=_safe_str(row.get("line")),
                shift=_safe_str(row.get("shift")),
                metric_date=_safe_date(row.get("date")),
                period_type=_safe_str(row.get("period_type")) or "daily",
                production_volume=_safe_float(row.get("production_volume")),
                target_volume=_safe_float(row.get("target_volume")),
                scrap_quantity=_safe_float(row.get("scrap_quantity")),
                scrap_percent=_safe_float(row.get("scrap_percent")),
                oee=_safe_float(row.get("oee")),
                downtime_minutes=_safe_float(row.get("downtime_minutes")),
                downtime_reason=_safe_str(row.get("downtime_reason")),
                mtbf=_safe_float(row.get("mtbf")),
                mttr=_safe_float(row.get("mttr")),
                copq=_safe_float(row.get("copq")),
                expense_actual=_safe_float(row.get("expense_actual")),
                expense_budget=_safe_float(row.get("expense_budget")),
            )
            db.add(kpi)
            rows_inserted += 1

        uf.status = "parsed"
        db.commit()

        audit.status = "success"
        audit.output_json = json.dumps({"file_id": uf.id, "rows": rows_inserted})
        db.commit()

        return {"file_id": uf.id, "rows_parsed": rows_inserted, "filename": original_name}

    except Exception as e:
        logger.error(f"CSV parse failed: {e}")
        audit.status = "failed"
        audit.error_message = str(e)
        db.commit()
        raise
