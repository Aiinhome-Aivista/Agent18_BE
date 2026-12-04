"""connectors table — stores data connector credentials and metadata."""
from sqlalchemy import Column, Integer, String, DateTime, Text
from datetime import datetime
from app.database import Base


class Connector(Base):
    __tablename__ = "connectors"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    connector_type = Column(String(50), nullable=False, default="CSV")  # CSV, GOOGLE, etc.
    detail = Column(String(512), nullable=True, default="Not configured")
    status = Column(String(50), nullable=False, default="Not Configured")  # Not Configured | Active
    # Optional credential / config fields
    source_url = Column(Text, nullable=True)        # e.g. Google Sheets URL
    file_path = Column(String(512), nullable=True)  # last uploaded file path for CSV
    # Sync tracking — used by the background scheduler to clean up old data before re-import
    last_file_id = Column(Integer, nullable=True)   # ID of the last uploaded_files record for this connector
    last_synced_at = Column(DateTime, nullable=True)  # Timestamp of last successful auto-sync
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
