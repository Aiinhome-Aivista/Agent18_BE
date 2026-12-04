"""
Google Sheets Sync Scheduler
-----------------------------
Uses APScheduler to automatically re-fetch all active GOOGLE connectors
every SYNC_INTERVAL_SECONDS seconds without any user interaction.

Each sync cycle:
  1. Finds all connectors with connector_type='GOOGLE' and status='Active'
  2. Calls fetch_and_parse_google_sheet() for each (with cleanup of old rows)
  3. Updates connector.last_file_id and connector.last_synced_at
  4. Updates connector.detail with the new row count
"""
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.database import SessionLocal
from app.utils.logger import get_logger
from app.utils.config import settings

logger = get_logger("sync_scheduler")

SYNC_INTERVAL_SECONDS = 15  # How often to re-fetch every active Google Sheet


def sync_all_google_connectors() -> None:
    """
    Background job: re-fetches data for every active GOOGLE connector.
    Runs in its own DB session so it is fully independent of HTTP requests.
    """
    db = SessionLocal()
    try:
        from app.models.connector import Connector
        from app.services.google_sheets_service import fetch_and_parse_google_sheet

        active = (
            db.query(Connector)
            .filter(
                Connector.connector_type == "GOOGLE",
                Connector.status == "Active",
                Connector.source_url.isnot(None),
            )
            .all()
        )

        if not active:
            logger.debug("Sync: no active GOOGLE connectors found.")
            return

        logger.info(f"Sync: syncing {len(active)} GOOGLE connector(s)…")

        for connector in active:
            try:
                result = fetch_and_parse_google_sheet(
                    url=connector.source_url,
                    db=db,
                    upload_dir=settings.UPLOAD_DIR,
                    last_file_id=connector.last_file_id,
                )
                connector.last_file_id   = result["file_id"]
                connector.last_synced_at = datetime.utcnow()
                connector.detail         = f"Auto-synced {result['rows_parsed']} rows from Google Sheets"
                connector.status         = "Active"
                db.commit()
                logger.info(
                    f"Sync ✓ connector id={connector.id} name='{connector.name}' "
                    f"rows={result['rows_parsed']}"
                )
            except Exception as e:
                db.rollback()
                logger.error(
                    f"Sync ✗ connector id={connector.id} name='{connector.name}': {e}"
                )
                # Mark connector as sync-error but keep it active so it retries
                try:
                    connector.detail = f"Sync error: {str(e)[:200]}"
                    connector.last_synced_at = datetime.utcnow()
                    db.commit()
                except Exception:
                    db.rollback()

    except Exception as e:
        logger.error(f"Sync job crashed unexpectedly: {e}")
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    """Create, configure, and start the APScheduler instance."""
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(
        func=sync_all_google_connectors,
        trigger=IntervalTrigger(seconds=SYNC_INTERVAL_SECONDS),
        id="google_sheets_sync",
        name="Google Sheets Auto-Sync",
        replace_existing=True,
        max_instances=1,          # prevent overlapping runs
        coalesce=True,            # skip missed runs instead of stacking
    )
    scheduler.start()
    logger.info(
        f"Google Sheets sync scheduler started — "
        f"interval: {SYNC_INTERVAL_SECONDS}s"
    )
    return scheduler
