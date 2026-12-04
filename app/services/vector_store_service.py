"""
Knowledge Base Builder Agent + RAG retrieval.
Uses ChromaDB (persistent) for narrative and KPI context.
Falls back gracefully if Chroma is not installed/available.
"""
from typing import List, Dict, Any, Optional
from app.utils.config import settings
from app.utils.logger import get_logger

logger = get_logger("vector_store_service")

_client = None
_collection = None
_AVAILABLE = False

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    _client = chromadb.PersistentClient(path=settings.CHROMA_DB_DIR)
    _collection = _client.get_or_create_collection(
        name="mfg_knowledge",
        metadata={"hnsw:space": "cosine"},
    )
    _AVAILABLE = True
    logger.info("ChromaDB initialized.")
except Exception as e:
    logger.warning(f"ChromaDB unavailable, RAG will operate in keyword-only mode: {e}")


# Pre-seed glossary on first run
_SEEDED = False


def _seed_glossary():
    global _SEEDED
    if _SEEDED or not _AVAILABLE:
        return
    docs = [
        ("OEE (Overall Equipment Effectiveness) is a composite metric of availability, performance, and quality. World-class target is typically 85%.", {"type": "glossary"}, "g_oee"),
        ("Scrap percent measures the share of output rejected. High scrap directly inflates COPQ.", {"type": "glossary"}, "g_scrap"),
        ("COPQ (Cost of Poor Quality) captures all costs from quality failures including rework and scrap.", {"type": "glossary"}, "g_copq"),
        ("MTBF (Mean Time Between Failures) and MTTR (Mean Time To Repair) are core reliability metrics. Higher MTBF and lower MTTR are better.", {"type": "glossary"}, "g_reliability"),
        ("Downtime minutes refer to unplanned production stoppage time, the single biggest detractor of OEE.", {"type": "glossary"}, "g_downtime"),
        ("Expense variance is computed as (actual - budget)/budget * 100. Positive variance > threshold is unfavorable.", {"type": "glossary"}, "g_expense"),
    ]
    try:
        _collection.add(
            documents=[d[0] for d in docs],
            metadatas=[d[1] for d in docs],
            ids=[d[2] for d in docs],
        )
        _SEEDED = True
        logger.info("Glossary seeded into ChromaDB.")
    except Exception as e:
        logger.warning(f"Glossary seed skipped (may already exist): {e}")
        _SEEDED = True


def add_narrative_document(report_id: int, plant: str, period_type: str, text: str,
                            metadata: Optional[Dict[str, Any]] = None) -> None:
    if not _AVAILABLE:
        return
    _seed_glossary()
    md = {"type": "narrative", "report_id": report_id, "plant": plant, "period_type": period_type}
    if metadata:
        md.update(metadata)
    try:
        _collection.add(
            documents=[text],
            metadatas=[md],
            ids=[f"narrative_{report_id}"],
        )
    except Exception as e:
        # If already exists, update
        try:
            _collection.update(
                documents=[text],
                metadatas=[md],
                ids=[f"narrative_{report_id}"],
            )
        except Exception as e2:
            logger.warning(f"Vector add/update failed: {e2}")


def add_kpi_summary(plant: str, period_type: str, summary_text: str, scope_id: str) -> None:
    if not _AVAILABLE:
        return
    _seed_glossary()
    try:
        _collection.add(
            documents=[summary_text],
            metadatas=[{"type": "kpi_summary", "plant": plant, "period_type": period_type}],
            ids=[f"kpi_{scope_id}"],
        )
    except Exception as e:
        try:
            _collection.update(
                documents=[summary_text],
                metadatas=[{"type": "kpi_summary", "plant": plant, "period_type": period_type}],
                ids=[f"kpi_{scope_id}"],
            )
        except Exception as e2:
            logger.warning(f"KPI summary vector add/update failed: {e2}")


def retrieve_context(query: str, plant: Optional[str] = None,
                     period_type: Optional[str] = None, n: int = 5) -> List[Dict[str, Any]]:
    """Return top-N relevant chunks for the query."""
    if not _AVAILABLE:
        return []
    _seed_glossary()
    where: Dict[str, Any] = {}
    # Chroma 'where' supports $and across multiple conditions
    conds = []
    if plant:
        conds.append({"plant": {"$eq": plant}})
    if period_type:
        conds.append({"period_type": {"$eq": period_type}})
    if conds:
        where = conds[0] if len(conds) == 1 else {"$and": conds}
    try:
        res = _collection.query(
            query_texts=[query],
            n_results=n,
            where=where or None,
        )
        out: List[Dict[str, Any]] = []
        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        ids = (res.get("ids") or [[]])[0]
        for i, d in enumerate(docs):
            out.append({
                "id": ids[i] if i < len(ids) else None,
                "text": d,
                "metadata": metas[i] if i < len(metas) else {},
            })
        return out
    except Exception as e:
        logger.warning(f"Chroma query failed: {e}")
        return []
