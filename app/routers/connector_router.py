"""
Connector endpoints:
  POST /api/v1/connectors       — create/register a connector
  GET  /api/v1/connectors       — list all connectors
  PUT  /api/v1/connectors/{id}  — edit a specific connector
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime

from app.database import get_db
from app.models.connector import Connector
from app.schemas.connector_schema import (
    ConnectorCreate,
    ConnectorUpdate,
    ConnectorResponse,
    ConnectorListResponse,
    ConnectorCreateResponse,
    ConnectorUpdateResponse,
)
from app.utils.config import settings
from app.utils.logger import get_logger

router = APIRouter(prefix="/api/v1/connectors", tags=["connectors"])
logger = get_logger("connector_router")


@router.post("", response_model=ConnectorCreateResponse, status_code=201)
def create_connector(payload: ConnectorCreate, db: Session = Depends(get_db)):
    """
    Register a new connector.
    - For GOOGLE type: fetches the public Google Sheet as CSV and parses KPI rows.
    - For CSV type: just saves the connector record (file is uploaded separately).
    """
    rows_parsed: int | None = None

    # ── Google Sheets: fetch + parse immediately ──────────────────────────────
    if payload.connector_type == "GOOGLE":
        if not payload.source_url:
            raise HTTPException(
                status_code=400,
                detail="source_url (Google Sheets URL) is required for GOOGLE connectors."
            )
        try:
            from app.services.google_sheets_service import fetch_and_parse_google_sheet
            result = fetch_and_parse_google_sheet(
                url=payload.source_url,
                db=db,
                upload_dir=settings.UPLOAD_DIR,
                last_file_id=None,  # first connect — nothing to clean up yet
            )
            rows_parsed = result["rows_parsed"]
            payload.detail = f"Fetched {rows_parsed} rows from Google Sheets"
            payload.status = "Active"
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        except Exception as e:
            logger.error(f"Google Sheets fetch failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to fetch Google Sheet data: {e}"
            )

    # ── Persist connector record ──────────────────────────────────────────────
    connector = Connector(
        name=payload.name,
        connector_type=payload.connector_type,
        detail=payload.detail or "Not configured",
        status=payload.status or "Not Configured",
        source_url=payload.source_url,
        file_path=payload.file_path,
        last_file_id=result["file_id"] if rows_parsed is not None else None,
        last_synced_at=datetime.utcnow() if rows_parsed is not None else None,
    )
    db.add(connector)
    try:
        db.commit()
        db.refresh(connector)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create connector: {e}")
        raise HTTPException(status_code=500, detail="Could not save connector.")

    logger.info(f"Connector created: id={connector.id} name={connector.name} type={connector.connector_type}")

    msg = "Connector created successfully."
    if rows_parsed is not None:
        msg = f"Google Sheet connected — {rows_parsed} rows imported successfully."

    return ConnectorCreateResponse(
        success=True,
        message=msg,
        rows_parsed=rows_parsed,
        data=ConnectorResponse.from_orm(connector),
    )


@router.get("", response_model=ConnectorListResponse)
def list_connectors(db: Session = Depends(get_db)):
    """Return all registered connectors."""
    connectors = db.query(Connector).order_by(Connector.created_at.asc()).all()
    return ConnectorListResponse(
        success=True,
        count=len(connectors),
        data=[ConnectorResponse.from_orm(c) for c in connectors],
    )


@router.put("/{connector_id}", response_model=ConnectorUpdateResponse)
def update_connector(
    connector_id: int,
    payload: ConnectorUpdate,
    db: Session = Depends(get_db),
):
    """
    Edit an existing connector by ID.
    - Only provided fields are updated.
    - For GOOGLE type with a changed source_url: re-fetches + re-parses the sheet.
    """
    connector = db.query(Connector).filter(Connector.id == connector_id).first()
    if not connector:
        raise HTTPException(status_code=404, detail=f"Connector {connector_id} not found.")

    rows_parsed: int | None = None

    # Determine effective type (use updated type if provided, else existing)
    effective_type = payload.connector_type or connector.connector_type
    effective_url  = payload.source_url if payload.source_url is not None else connector.source_url

    # Re-fetch Google Sheet if type is GOOGLE and URL changed (or type just switched to GOOGLE)
    url_changed  = payload.source_url is not None and payload.source_url != connector.source_url
    type_changed_to_google = payload.connector_type == "GOOGLE" and connector.connector_type != "GOOGLE"

    if effective_type == "GOOGLE" and (url_changed or type_changed_to_google):
        if not effective_url:
            raise HTTPException(
                status_code=400,
                detail="source_url is required for GOOGLE connectors."
            )
        try:
            from app.services.google_sheets_service import fetch_and_parse_google_sheet
            result = fetch_and_parse_google_sheet(
                url=effective_url,
                db=db,
                upload_dir=settings.UPLOAD_DIR,
            )
            rows_parsed = result["rows_parsed"]
            # Override detail + status after successful re-fetch
            payload.detail = f"Fetched {rows_parsed} rows from Google Sheets"
            payload.status = "Active"
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        except Exception as e:
            logger.error(f"Google Sheets re-fetch failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to fetch Google Sheet data: {e}"
            )

    # Apply only the non-None fields from payload
    update_data = payload.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(connector, field, value)

    try:
        db.commit()
        db.refresh(connector)
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update connector {connector_id}: {e}")
        raise HTTPException(status_code=500, detail="Could not update connector.")

    logger.info(f"Connector updated: id={connector.id} name={connector.name}")

    msg = "Connector updated successfully."
    if rows_parsed is not None:
        msg = f"Google Sheet reconnected — {rows_parsed} rows re-imported."

    return ConnectorUpdateResponse(
        success=True,
        message=msg,
        rows_parsed=rows_parsed,
        data=ConnectorResponse.from_orm(connector),
    )
