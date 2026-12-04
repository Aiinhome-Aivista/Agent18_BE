"""
Narrative Generator Agent.
Builds prompts that constrain the LLM to use only provided KPI facts
and produces structured leadership-ready narrative sections.
"""
import json
from typing import Dict, Any, List
from app.services.llm_service import call_llm
from app.utils.logger import get_logger

logger = get_logger("narrative_generator_service")


def _build_facts_block(scorecard: Dict[str, Any], pop: Dict[str, Any],
                       anomalies: List[Dict[str, Any]], drivers: List[Dict[str, Any]],
                       plant: str, period_type: str, period_start: str, period_end: str) -> str:
    return json.dumps({
        "plant": plant,
        "period_type": period_type,
        "period_start": period_start,
        "period_end": period_end,
        "kpi_scorecard": scorecard,
        "period_over_period": pop,
        "anomalies_count": len(anomalies),
        "top_anomalies": anomalies[:10],
        "drivers": drivers,
    }, default=str, indent=2)


def generate_narrative(
    plant: str,
    period_type: str,
    period_start: str,
    period_end: str,
    scorecard: Dict[str, Any],
    pop: Dict[str, Any],
    anomalies: List[Dict[str, Any]],
    drivers: List[Dict[str, Any]],
    retrieved_context: str = "",
) -> Dict[str, str]:
    """
    Generate the narrative as a dict of sections.
    Returns: {executive_summary, production, scrap_copq, reliability,
              expense, anomaly_callouts, recommendations, full_narrative}
    """
    facts = _build_facts_block(scorecard, pop, anomalies, drivers,
                               plant, period_type, period_start, period_end)

    prompt = f"""
You will write a manufacturing performance narrative for plant leadership.

STRICT RULES:
1. Use ONLY the numbers, anomalies, drivers, and variances provided in FACTS.
2. Do NOT invent or estimate any number.
3. If a value is null or missing, write "unavailable".
4. Keep it concise and leadership-friendly.
5. Output MUST be valid JSON exactly matching the schema below — no markdown, no preamble.

FACTS (the only source of truth):
{facts}

ADDITIONAL CONTEXT (optional, from RAG):
{retrieved_context or "(none)"}

OUTPUT SCHEMA (return only this JSON):
{{
  "executive_summary": "3-5 sentence summary citing key numbers from FACTS.",
  "production": "Paragraph on production volume vs target and vs previous period.",
  "scrap_copq": "Paragraph on scrap %, scrap quantity and COPQ.",
  "reliability": "Paragraph on OEE, MTBF, MTTR and downtime.",
  "expense": "Paragraph on expense actual vs budget variance.",
  "anomaly_callouts": "Bulleted plain-text list of the most material anomalies (1-5 items).",
  "recommendations": "Bulleted plain-text list of 3-5 actionable recommendations and a watchlist."
}}
""".strip()

    response = call_llm(prompt)
    # Parse JSON output
    sections = _parse_sections(response)

    full = "\n\n".join([
        f"EXECUTIVE SUMMARY\n{sections.get('executive_summary','')}",
        f"PRODUCTION & VOLUME\n{sections.get('production','')}",
        f"SCRAP & COPQ\n{sections.get('scrap_copq','')}",
        f"RELIABILITY\n{sections.get('reliability','')}",
        f"EXPENSE & COST\n{sections.get('expense','')}",
        f"ANOMALY CALLOUTS\n{sections.get('anomaly_callouts','')}",
        f"RECOMMENDATIONS & WATCHLIST\n{sections.get('recommendations','')}",
    ])
    sections["full_narrative"] = full
    return sections


def _parse_sections(text: str) -> Dict[str, str]:
    """Robust JSON extraction with fallback to plain text."""
    try:
        sections = json.loads(text)
    except Exception:
        try:
            s = text.index("{")
            e = text.rindex("}") + 1
            sections = json.loads(text[s:e])
        except Exception:
            logger.warning("Narrative JSON parse failed; using plain text fallback.")
            sections = {
                "executive_summary": text[:500],
                "production": "",
                "scrap_copq": "",
                "reliability": "",
                "expense": "",
                "anomaly_callouts": "",
                "recommendations": "",
            }

    # Normalize all fields to always be strings
    normalized = {}
    for k in ["executive_summary", "production", "scrap_copq", "reliability", "expense", "anomaly_callouts", "recommendations"]:
        v = sections.get(k, "")
        if isinstance(v, list):
            normalized[k] = "\n".join(str(item) for item in v if item is not None)
        elif v is None:
            normalized[k] = ""
        else:
            normalized[k] = str(v)
    return normalized


def extract_recommendations(sections: Dict[str, str]) -> List[str]:
    rec_text = sections.get("recommendations", "") or ""
    lines = [ln.strip(" -•\t") for ln in rec_text.splitlines() if ln.strip()]
    return [ln for ln in lines if ln][:8]
