"""OpenRouter rerank wrapper (Cohere-compatible shape).

POST {OPENROUTER_BASE_URL}/rerank
    body: {"model", "query", "documents": [str], "top_n"}
    resp: {"results": [{"index", "relevance_score", "document"}]}
"""

from __future__ import annotations

import logging
import os
from typing import TypeVar

import httpx
from dotenv import load_dotenv
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from backend.config import rag_config

load_dotenv()

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
T = TypeVar("T")


def _rerank_model() -> str:
    return (
        os.getenv("OPENROUTER_RERANK_MODEL")
        or rag_config().get("rerank_model")
        or "cohere/rerank-v3.5"
    )


def _headers() -> dict[str, str]:
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set (check .env)")
    return {
        "Authorization": f"Bearer {key}",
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
def _rerank_request(query: str, documents: list[str], top_n: int, model: str) -> list[dict]:
    base = os.getenv("OPENROUTER_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(
            f"{base}/rerank",
            headers=_headers(),
            json={"model": model, "query": query, "documents": documents, "top_n": top_n},
        )
        if resp.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"OpenRouter /rerank {resp.status_code}: {resp.text[:500]}",
                request=resp.request,
                response=resp,
            )
        return resp.json().get("results") or []


def rerank(
    query: str,
    items: list[T],
    *,
    text_of,  # noqa: ANN001 — callable T -> str, kept untyped for generic friendliness
    top_n: int,
    model: str | None = None,
) -> list[tuple[T, float]]:
    """Rerank `items` by `query`. Returns (item, relevance_score) sorted by score desc.

    `text_of(item)` extracts the document text from each item.
    """
    if not items:
        return []
    documents = [text_of(it) for it in items]
    results = _rerank_request(query, documents, min(top_n, len(items)), model or _rerank_model())
    out: list[tuple[T, float]] = []
    for r in results:
        idx = int(r["index"])
        score = float(r["relevance_score"])
        out.append((items[idx], score))
    return out
