import hashlib
import logging
import math
from typing import List, Literal

import httpx

from src.config import settings

logger = logging.getLogger(__name__)

DIMENSIONS = 1536
OFFLINE_MODEL = "offline-test"
Kind = Literal["query", "document"]


class EmbeddingUnavailableError(Exception):
    """A real embedding was expected (an API key is configured) but the provider
    failed, so callers fail loudly instead of indexing a meaningless vector."""


def _pseudo_embedding(text: str, dim: int = DIMENSIONS) -> List[float]:
    """Deterministic vector from word hashes, for development without any key."""
    vec = [0.0] * dim
    for word in text.lower().split():
        vec[int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16) % dim] += 1.0
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0:
        return [1.0] + [0.0] * (dim - 1)
    return [x / norm for x in vec]


class EmbeddingService:
    """Texts as vectors, from OpenAI or Google.

    Vectors of two models cannot be compared, so every stored passage keeps the
    name of its model and a search only looks at passages of the current one.
    """

    @staticmethod
    def provider() -> str:
        chosen = settings.EMBEDDING_PROVIDER.strip().lower()
        if chosen:
            return chosen
        if settings.OPENAI_API_KEY:
            return "openai"
        return "gemini" if settings.GEMINI_API_KEY else "offline"

    @classmethod
    def model(cls) -> str:
        """Name stored with every passage."""
        return {"openai": settings.OPENAI_EMBEDDING_MODEL, "gemini": settings.GEMINI_EMBEDDING_MODEL}.get(cls.provider(), OFFLINE_MODEL)

    @classmethod
    async def generate_embedding(cls, text: str, kind: Kind = "query") -> List[float]:
        # A customer is waiting for a query; a document is indexed in the background.
        return (await cls._embed([text or "empty"], kind, timeout=4.0 if kind == "query" else 15.0))[0]

    @classmethod
    async def generate_batch_embeddings(cls, texts: List[str], kind: Kind = "document") -> List[List[float]]:
        return await cls._embed(texts, kind, timeout=15.0) if texts else []

    @classmethod
    async def _embed(cls, texts: List[str], kind: Kind, timeout: float) -> List[List[float]]:
        provider = cls.provider()
        if provider == "offline":
            return [_pseudo_embedding(text) for text in texts]
        embed = {"openai": cls._openai, "gemini": cls._gemini}.get(provider)
        try:
            if embed is None:
                raise ValueError(f"EMBEDDING_PROVIDER must be openai or gemini, not {provider!r}")
            vectors = await embed([text.replace("\n", " ") for text in texts], kind, timeout)
            if len(vectors) != len(texts) or any(len(vector) != DIMENSIONS for vector in vectors):
                raise ValueError("the provider returned a wrong number or size of vectors")
            return vectors
        except Exception as e:
            logger.error(f"[EmbeddingService] {provider} failed: {e}")
            raise EmbeddingUnavailableError(str(e)) from e

    @staticmethod
    async def _openai(texts: List[str], kind: Kind, timeout: float) -> List[List[float]]:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, max_retries=0, timeout=timeout)
        response = await client.embeddings.create(model=settings.OPENAI_EMBEDDING_MODEL, input=texts, dimensions=DIMENSIONS)
        return [item.embedding for item in response.data]

    @staticmethod
    async def _gemini(texts: List[str], kind: Kind, timeout: float) -> List[List[float]]:
        model = f"models/{settings.GEMINI_EMBEDDING_MODEL}"
        # Google's format for a search: the task is part of the text.
        prefix = "task: search result | query: " if kind == "query" else "title: none | text: "
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/{model}:batchEmbedContents",
                headers={"x-goog-api-key": settings.GEMINI_API_KEY or ""},
                json={"requests": [
                    {"model": model, "content": {"parts": [{"text": prefix + text}]}, "outputDimensionality": DIMENSIONS} for text in texts
                ]},
            )
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}: {response.text[:200]}")
        return [item["values"] for item in response.json()["embeddings"]]
