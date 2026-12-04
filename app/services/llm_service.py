"""
LLM Service: a reusable interface for calling either Mistral API or local Ollama.

Provider selection rule (from .env):
- If MISTRAL_API_KEY is non-empty -> use Mistral API.
- Else if OLLAMA_BASE_URL + OLLAMA_MODEL are set -> use Ollama.
This lets you swap providers by just editing .env. Both keys can coexist;
the "active" one is whatever has a real value.
"""
import json
import time
from typing import Optional
import requests

from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("llm_service")


SYSTEM_INSTRUCTION = (
    "You are a manufacturing performance analyst. Generate accurate, concise, "
    "leadership-ready narratives using only the provided KPI data, variance "
    "calculations, anomaly results, and retrieved context. Do not invent numbers. "
    "If data is missing, clearly say unavailable."
)


def _safe_log_prompt(prompt: str) -> str:
    # Trim very long prompts in logs to keep them readable
    if len(prompt) > 600:
        return prompt[:600] + " ...[truncated]"
    return prompt


def _call_mistral(prompt: str, system: str = SYSTEM_INSTRUCTION) -> str:
    url = f"{settings.MISTRAL_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.MISTRAL_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.MISTRAL_MODEL or "mistral-small-latest",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 1500,
    }
    r = requests.post(url, headers=headers, json=payload, timeout=settings.LLM_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    return data["choices"][0]["message"]["content"].strip()


def _call_ollama(prompt: str, system: str = SYSTEM_INSTRUCTION) -> str:
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate"
    payload = {
        "model": settings.OLLAMA_MODEL or "mistral:latest",
        "prompt": f"<<SYS>>{system}<</SYS>>\n\n{prompt}",
        "stream": False,
        "options": {"temperature": 0.2},
    }
    r = requests.post(url, json=payload, timeout=settings.LLM_TIMEOUT)
    r.raise_for_status()
    data = r.json()
    return (data.get("response") or "").strip()


def call_llm(prompt: str, system: Optional[str] = None) -> str:
    """
    Reusable LLM call with timeout, error handling, and safe logging.
    Returns the LLM text. On total failure, returns a graceful fallback string
    so the rest of the pipeline can still complete.
    """
    sys_msg = system or SYSTEM_INSTRUCTION
    provider = settings.get_llm_provider()
    logger.info(f"LLM provider selected: {provider}")
    logger.info(f"LLM prompt (truncated): {_safe_log_prompt(prompt)}")

    start = time.time()
    try:
        if provider == "mistral":
            try:
                text = _call_mistral(prompt, sys_msg)
            except Exception as e:
                if (settings.OLLAMA_BASE_URL or "").strip() and (settings.OLLAMA_MODEL or "").strip():
                    logger.warning(f"Mistral LLM call failed ({e}). Falling back to Ollama...")
                    text = _call_ollama(prompt, sys_msg)
                else:
                    raise
        elif provider == "ollama":
            text = _call_ollama(prompt, sys_msg)
        else:
            logger.warning("No LLM provider is configured. Returning placeholder.")
            return (
                "LLM provider is not configured. Please set MISTRAL_API_KEY or "
                "OLLAMA_BASE_URL in .env to enable narrative generation."
            )
        logger.info(f"LLM call complete in {round(time.time()-start,2)}s, chars={len(text)}")
        return text
    except requests.Timeout:
        logger.error("LLM call timed out.")
        return "Narrative generation timed out. Please retry."
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return f"Narrative generation failed: {e}"


def call_llm_json(prompt: str, system: Optional[str] = None) -> dict:
    """
    Ask the LLM to return JSON. Wraps call_llm and parses safely.
    """
    raw = call_llm(prompt, system)
    # Try to extract JSON if surrounded by other text
    try:
        return json.loads(raw)
    except Exception:
        # Try to find {...}
        try:
            start = raw.index("{")
            end = raw.rindex("}") + 1
            return json.loads(raw[start:end])
        except Exception:
            logger.warning("LLM returned non-JSON response; wrapping as text.")
            return {"text": raw}
