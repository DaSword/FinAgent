"""Embeddings: dense via OpenRouter, sparse (BM25) via FastEmbed.

Dense: POST {OPENROUTER_BASE_URL}/embeddings with the OpenAI-compatible shape.
Sparse: FastEmbed `Qdrant/bm25` locally; no API cost.
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache

import httpx
from dotenv import load_dotenv
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from backend.config import rag_config
from backend.rag.models import SparseVector

load_dotenv()

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DENSE_BATCH = 100


def _base_url() -> str:
    return os.getenv("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def _api_key() -> str:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set (check .env)")
    return key


def _embed_model() -> str:
    return (
        os.getenv("OPENROUTER_EMBED_MODEL")
        or rag_config().get("embed_model")
        or "perplexity/pplx-embed-v1-0.6b"
    )


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {_api_key()}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv("OPENROUTER_REFERER", "https://github.com/finagent"),
        "X-Title": os.getenv("OPENROUTER_TITLE", "finagent"),
    }


@retry(
    reraise=True,
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((httpx.HTTPError,)),
)
def _embed_dense_batch(texts: list[str], *, model: str) -> list[list[float]]:
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(
            f"{_base_url()}/embeddings",
            headers=_headers(),
            json={"model": model, "input": texts, "encoding_format": "float"},
        )
        if resp.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"OpenRouter /embeddings {resp.status_code}: {resp.text[:500]}",
                request=resp.request,
                response=resp,
            )
        data = resp.json().get("data") or []
        data.sort(key=lambda d: d["index"])
        return [d["embedding"] for d in data]


def embed_dense(texts: list[str], *, model: str | None = None) -> list[list[float]]:
    """Batch-embed texts via OpenRouter. Returns one 1024-dim vector per input."""
    if not texts:
        return []
    chosen_model = model or _embed_model()
    out: list[list[float]] = []
    for i in range(0, len(texts), DENSE_BATCH):
        batch = texts[i : i + DENSE_BATCH]
        out.extend(_embed_dense_batch(batch, model=chosen_model))
    return out


@lru_cache(maxsize=1)
def _bm25():
    """Lazy-load FastEmbed BM25 (downloads model on first use)."""
    from fastembed import SparseTextEmbedding

    return SparseTextEmbedding(model_name="Qdrant/bm25")


def embed_sparse(texts: list[str]) -> list[SparseVector]:
    """BM25-style sparse vectors via FastEmbed. Returns indices+values per text."""
    if not texts:
        return []
    out: list[SparseVector] = []
    for emb in _bm25().embed(texts):
        out.append(
            SparseVector(
                indices=[int(i) for i in emb.indices.tolist()],
                values=[float(v) for v in emb.values.tolist()],
            )
        )
    return out
