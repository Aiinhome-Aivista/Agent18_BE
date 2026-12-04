"""POST /api/v1/chat/query"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.chatbot_service import answer_question
from app.schemas.chat_schema import ChatRequest, ChatResponse
from app.models.chatbot_session import ChatbotSession

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@router.post("/query", response_model=ChatResponse)
def chat_query(req: ChatRequest, db: Session = Depends(get_db)):
    result = answer_question(req.question, req.plant, req.period_type, db)
    
    # Save session to database
    session_record = ChatbotSession(
        user_id=req.user_id,
        session_summary=f"Q: {req.question}\nA: {result['answer']}"
    )
    db.add(session_record)
    db.commit()

    return ChatResponse(success=True, answer=result["answer"], sources=result["sources"])
