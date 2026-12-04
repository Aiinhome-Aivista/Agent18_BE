"""Pydantic schemas for chatbot endpoint."""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class ChatRequest(BaseModel):
    question: str
    plant: Optional[str] = None
    period_type: Optional[str] = None
    user_id: Optional[str] = "anonymous"


class ChatResponse(BaseModel):
    success: bool = True
    answer: str
    sources: List[Dict[str, Any]] = []
