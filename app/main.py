"""FastAPI application entry."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import upload_router, kpi_router, report_router, chat_router, auth_router, connector_router
from app.services.sync_scheduler import start_scheduler
from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("main")
_scheduler = None

app = FastAPI(
    title="Manufacturing Performance Narrative Agent",
    version="1.0.0",
    description=(
        "AI agent that automatically generates daily, weekly, and monthly manufacturing "
        "performance narratives. Uploads KPI data, computes variances and anomalies, "
        "generates leadership-ready DOCX/PDF reports, and answers questions via RAG."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    global _scheduler
    logger.info("Starting Manufacturing Performance Narrative Agent")
    logger.info(f"LLM provider: {settings.get_llm_provider()}")
    init_db()
    _scheduler = start_scheduler()


@app.on_event("shutdown")
def shutdown():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Sync scheduler stopped.")


@app.get("/")
def root():
    return {
        "service": "Manufacturing Performance Narrative Agent",
        "version": "1.0.0",
        "llm_provider": settings.get_llm_provider(),
        "docs": "/docs",
    }


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "llm_provider": settings.get_llm_provider()}


# Routers
app.include_router(upload_router.router)
app.include_router(kpi_router.router)
app.include_router(report_router.router)
app.include_router(chat_router.router)
app.include_router(auth_router.router)
app.include_router(connector_router.router)
