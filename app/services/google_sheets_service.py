"""
Google Sheets Service
---------------------
Fetches a publicly shared Google Sheet as CSV using Google's built-in
export endpoint — no credentials or API key required.

The sheet must be shared with "Anyone with the link can view".

Export URL format:
  https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}
"""
import re
import os
import uuid
import requests
from datetime import datetime
from sqlalchemy.orm import Session

from app.services.file_parser_service import parse_and_store_csv
from app.utils.logger import get_logger

logger = get_logger("google_sheets_service")

# Regex to extract spreadsheet ID from various Google Sheets URL formats
_SHEET_ID_RE = re.compile(
    r"https://docs\.google\.com/spreadsheets/d/([a-zA-Z0-9_\-]+)"
)
# Optional gid (tab) in the URL hash or query param
_GID_RE = re.compile(r"[#&?]gid=(\d+)")


def extract_sheet_id(url: str) -> str:
    """Extract the spreadsheet ID from a Google Sheets URL."""
    m = _SHEET_ID_RE.search(url)
    if not m:
        raise ValueError(
            "Invalid Google Sheets URL. Expected format: "
            "https://docs.google.com/spreadsheets/d/<SHEET_ID>/..."
        )
    return m.group(1)


def extract_gid(url: str) -> str | None:
    """Extract the sheet tab gid from the URL (optional)."""
    m = _GID_RE.search(url)
    return m.group(1) if m else None


def build_csv_export_url(sheet_id: str, gid: str | None = None) -> str:
    """Build the direct CSV export URL for a public Google Sheet."""
    base = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    if gid:
        base += f"&gid={gid}"
    return base


def _cleanup_old_data(last_file_id: int | None, db: Session) -> None:
    """
    Delete manufacturing_kpi rows and the uploaded_file record
    associated with the previous sync, to avoid data duplication.
    """
    if last_file_id is None:
        return
    try:
        from app.models.manufacturing_kpi import ManufacturingKPI
        from app.models.uploaded_file import UploadedFile

        deleted_kpis = db.query(ManufacturingKPI).filter(
            ManufacturingKPI.file_id == last_file_id
        ).delete(synchronize_session=False)

        db.query(UploadedFile).filter(
            UploadedFile.id == last_file_id
        ).delete(synchronize_session=False)

        db.commit()
        logger.info(f"Cleaned up {deleted_kpis} KPI rows for old file_id={last_file_id}")
    except Exception as e:
        db.rollback()
        logger.warning(f"Cleanup of old file_id={last_file_id} failed (non-fatal): {e}")


def fetch_and_parse_google_sheet(
    url: str,
    db: Session,
    upload_dir: str,
    last_file_id: int | None = None,
) -> dict:
    """
    1. Optionally clean up KPI rows from the previous sync.
    2. Parse the sheet ID from the URL.
    3. Download the sheet as CSV (no auth needed for public sheets).
    4. Save to a temp file in upload_dir.
    5. Reuse parse_and_store_csv to validate + insert KPI rows.
    6. Return {file_id, rows_parsed, filename}.
    """
    # Remove stale data before re-importing
    _cleanup_old_data(last_file_id, db)

    sheet_id = extract_sheet_id(url)
    gid = extract_gid(url)
    csv_url = build_csv_export_url(sheet_id, gid)

    logger.info(f"Fetching Google Sheet CSV from: {csv_url}")

    try:
        response = requests.get(csv_url, timeout=30, allow_redirects=True)
    except requests.RequestException as e:
        raise ValueError(f"Could not reach Google Sheets: {e}")

    if response.status_code in (401, 403):
        raise ValueError(
            "Access denied. Make sure the sheet is shared as "
            "'Anyone with the link can view'."
        )
    if response.status_code != 200:
        raise ValueError(
            f"Failed to download sheet (HTTP {response.status_code}). "
            "Check that the URL is correct and the sheet is publicly shared."
        )

    # Check we actually got CSV content (not a Google login HTML page)
    content_type = response.headers.get("Content-Type", "")
    if "text/html" in content_type and "text/csv" not in content_type:
        raise ValueError(
            "Google redirected to a login page. The sheet must be shared as "
            "'Anyone with the link can view' (no sign-in required)."
        )

    # Save CSV bytes to a temp file
    safe_name = f"gsheet_{uuid.uuid4().hex}.csv"
    dest = os.path.join(upload_dir, safe_name)
    with open(dest, "wb") as f:
        f.write(response.content)

    logger.info(f"Google Sheet saved to {dest} ({len(response.content)} bytes)")

    # Reuse existing parser
    original_name = f"GoogleSheet_{sheet_id[:12]}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    result = parse_and_store_csv(dest, original_name, db)
    return result
