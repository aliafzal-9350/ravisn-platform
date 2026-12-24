"""Cross-encoder re-ranking (BAAI/bge-reranker-base through ONNX Runtime).

The model reads question and document together, which judges relevance far
better than comparing two separate vectors. It runs on the CPU, in a thread so
other conversations are not held up. Scores are probabilities (0 to 1).
"""
import asyncio
import logging
import math
import threading
from typing import List, Optional

from src.config import settings

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_model = None
_unavailable = False


def _load():
    global _model, _unavailable
    with _lock:
        if _model is None and not _unavailable:
            try:
                from fastembed.rerank.cross_encoder import TextCrossEncoder

                _model = TextCrossEncoder(model_name=settings.RERANKER_MODEL, cache_dir=settings.MODEL_CACHE_DIR, threads=2)
            except Exception as e:
                _unavailable = True
                logger.error(f"[Reranker] {settings.RERANKER_MODEL} could not be loaded; using the simple score instead: {e}")
        return _model


def _score(question: str, documents: List[str]) -> Optional[List[float]]:
    model = _load()
    if model is None:
        return None
    return [1 / (1 + math.exp(-score)) for score in model.rerank(question, documents)]


async def rerank_scores(question: str, documents: List[str]) -> Optional[List[float]]:
    """Relevance of each document, or None when no re-ranker is available."""
    if not settings.RERANKER_MODEL or not documents:
        return None
    try:
        return await asyncio.to_thread(_score, question, documents)
    except Exception as e:
        logger.error(f"[Reranker] Scoring failed: {e}")
        return None
