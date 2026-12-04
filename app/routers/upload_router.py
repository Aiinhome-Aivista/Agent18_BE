"""POST /api/v1/files/upload"""
import os
import uuid
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.file_parser_service import parse_and_store_csv
from app.schemas.kpi_schema import UploadResponse
from app.utils.config import settings
from app.utils.logger import get_logger

router = APIRouter(prefix="/api/v1/files", tags=["files"])
logger = get_logger("upload_router")

ALLOWED_EXT = {".csv"}


@router.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    # File type validation
    name = file.filename or ""
    ext = os.path.splitext(name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"Only CSV files are accepted (got {ext}).")

    # Save file with safe unique name
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = os.path.join(settings.UPLOAD_DIR, safe_name)

    # Stream to disk while checking size
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    size = 0
    try:
        with open(dest, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    out.close()
                    os.remove(dest)
                    raise HTTPException(status_code=413,
                                        detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Save failed: {e}")
        raise HTTPException(status_code=500, detail="Could not save uploaded file.")

    try:
        result = parse_and_store_csv(dest, name, db)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Parse failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to parse CSV: {e}")

    return UploadResponse(
        success=True,
        file_id=result["file_id"],
        filename=result["filename"],
        rows_parsed=result["rows_parsed"],
        message="File uploaded and parsed successfully.",
    )
