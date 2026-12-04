"""
Centralized configuration loader.
Reads environment variables from .env and exposes them as a Settings object.
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from urllib.parse import quote_plus

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    # ---------- MySQL ----------
    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "manufacturing_agent")

    @property
    def DATABASE_URL(self) -> str:
        password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    # ---------- Ollama (local LLM) ----------
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "")
    LLM_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT", "300"))

    # ---------- Mistral API ----------
    MISTRAL_API_KEY: str = os.getenv("MISTRAL_API_KEY", "")
    MISTRAL_MODEL: str = os.getenv("MISTRAL_MODEL", "")
    MISTRAL_BASE_URL: str = os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1")

    # ---------- ChromaDB ----------
    CHROMA_DB_DIR: str = os.getenv("CHROMA_DB_DIR", str(BASE_DIR / "chroma_db"))

    # ---------- Storage ----------
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))
    REPORT_DIR: str = os.getenv("REPORT_DIR", str(BASE_DIR / "reports"))

    # ---------- Optional Redis ----------
    REDIS_URL: str = os.getenv("REDIS_URL", "")

    # ---------- Thresholds ----------
    SCRAP_THRESHOLD_PCT: float = float(os.getenv("SCRAP_THRESHOLD_PCT", "3.0"))
    OEE_TARGET: float = float(os.getenv("OEE_TARGET", "85.0"))
    DOWNTIME_HIGH_MIN: int = int(os.getenv("DOWNTIME_HIGH_MIN", "60"))
    EXPENSE_VARIANCE_PCT: float = float(os.getenv("EXPENSE_VARIANCE_PCT", "5.0"))
    PRODUCTION_VARIANCE_PCT: float = float(os.getenv("PRODUCTION_VARIANCE_PCT", "-5.0"))

    # ---------- File upload ----------
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "25"))

    # ---------- CORS ----------
    CORS_ORIGINS: list = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

    def get_llm_provider(self) -> str:
        """
        Decide which LLM provider to use.
        Rule: if a Mistral API key is configured (non-empty + non-placeholder), use Mistral.
        Otherwise fall back to Ollama (local). This lets you switch by editing .env.
        """
        key = (self.MISTRAL_API_KEY or "").strip()
        if key and not key.lower().startswith("disabled") and not key.lower() == "none":
            return "mistral"
        if (self.OLLAMA_BASE_URL or "").strip() and (self.OLLAMA_MODEL or "").strip():
            return "ollama"
        return "none"


settings = Settings()

# Ensure folders exist
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.REPORT_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.CHROMA_DB_DIR).mkdir(parents=True, exist_ok=True)
