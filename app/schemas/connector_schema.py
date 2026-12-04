"""Pydantic schemas for connector endpoints."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ConnectorCreate(BaseModel):
    name: str
    connector_type: str = "CSV"
    detail: Optional[str] = "Not configured"
    status: Optional[str] = "Not Configured"
    source_url: Optional[str] = None
    file_path: Optional[str] = None


class ConnectorUpdate(BaseModel):
    """All fields optional — only provided fields are updated (PATCH-style PUT)."""
    name: Optional[str] = None
    connector_type: Optional[str] = None
    detail: Optional[str] = None
    status: Optional[str] = None
    source_url: Optional[str] = None
    file_path: Optional[str] = None


class ConnectorResponse(BaseModel):
    id: int
    name: str
    connector_type: str
    detail: Optional[str] = None
    status: str
    source_url: Optional[str] = None
    file_path: Optional[str] = None
    last_file_id: Optional[int] = None
    last_synced_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConnectorListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[ConnectorResponse]


class ConnectorCreateResponse(BaseModel):
    success: bool = True
    message: str
    rows_parsed: Optional[int] = None   # populated for Google Sheets / CSV connectors
    data: ConnectorResponse


class ConnectorUpdateResponse(BaseModel):
    success: bool = True
    message: str
    rows_parsed: Optional[int] = None   # populated if Google Sheet was re-fetched
    data: ConnectorResponse
