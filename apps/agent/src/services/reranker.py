"""Cross-encoder re-ranking (BAAI/bge-reranker-base through ONNX Runtime).

The model reads question and document together, which judges relevance far
better than comparing two separate vectors. It runs on the CPU, in a thread so
other conversations are not held up. Scores are probabilities (0 to 1).

It is loaded in the background: the first start downloads about 1 GB, and no
customer waits for that. Until it is ready, search uses a simpler score.
"""
import asyncio
import logging
import math
import threading
from typing import List, Optional

from src.config import settings

logger = logging.getLogger(__name__)

# Loading from disk takes seconds; a download does not finish in this time.
LOAD_WAIT_SECONDS = 8.0

_lock = threading.Lock()
_loader: Optional[threading.Thread] = None
_model = None


def _load() -> None:
    global _model
    try:
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        _model = TextCrossEncoder(model_name=settings.RERANKER_MODEL, cache_dir=settings.MODEL_CACHE_DIR, threads=2)
        logger.info(f"[Reranker] {settings.RERANKER_MODEL} is ready")
    except Exception as e:
        logger.error(f"[Reranker] {settings.RERANKER_MODEL} could not be loaded; using the simple score until a restart: {e}")


def start_loading() -> Optional[threading.Thread]:
    """Load the model in the background, once. Called when a service starts."""
    global _loader
    if not settings.RERANKER_MODEL:
        return None
    with _lock:
        if _loader is None:
            _loader = threading.Thread(target=_load, name="reranker-loader", daemon=True)
            _loader.start()
        return _loader


def _score(question: str, documents: List[str], wait: Optional[float]) -> Optional[List[float]]:
    loader = start_loading()
    if _model is None and loader:
        loader.join(wait)
    if _model is None:
        logger.warning("[Reranker] Not ready; using the simple score")
        return None
    return [1 / (1 + math.exp(-score)) for score in _model.rerank(question, documents)]


async def rerank_scores(question: str, documents: List[str], wait: Optional[float] = LOAD_WAIT_SECONDS) -> Optional[List[float]]:
    """Relevance of each document, or None when no re-ranker is available. `wait=None` waits until it is loaded."""
    if not settings.RERANKER_MODEL or not documents:
        return None
    try:
        return await asyncio.to_thread(_score, question, documents, wait)
    except Exception as e:
        logger.error(f"[Reranker] Scoring failed: {e}")
        return None
