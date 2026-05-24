"""Hybrid retrieval over Qdrant + OpenRouter rerank.

Pipeline:
    1. Embed query (dense + sparse) in parallel-equivalent.
    2. Qdrant query_points with two prefetches (dense, sparse) and RRF fusion.
    3. If rerank_enabled: pass top `rerank_candidates` through OpenRouter rerank
       and take top `k`.
    4. Return list[Chunk].
"""

from __future__ import annotations

import logging
from datetime import datetime

from qdrant_client.models import (
    DatetimeRange,
    FieldCondition,
    Filter,
    Fusion,
    FusionQuery,
    MatchAny,
    Prefetch,
    SparseVector as QdrantSparseVector,
)

from backend.config import rag_config
from backend.rag.client import (
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    collection_name,
    get_qdrant,
)
from backend.rag.embed import embed_dense, embed_sparse
from backend.rag.models import Chunk, ChunkPayload
from backend.rag.rerank import rerank as _rerank

log = logging.getLogger(__name__)


def _build_filter(
    ticker: str,
    doc_types: list[str] | None,
    sections: list[str] | None,
    since: str | None,
) -> Filter:
    must: list[FieldCondition] = [
        FieldCondition(key="ticker", match=MatchAny(any=[ticker.upper()]))
    ]
    if doc_types:
        must.append(FieldCondition(key="doc_type", match=MatchAny(any=list(doc_types))))
    if sections:
        must.append(FieldCondition(key="section", match=MatchAny(any=list(sections))))
    if since:
        # Accept either "YYYY-MM-DD" or full ISO datetime.
        dt = datetime.fromisoformat(since) if "T" in since else datetime.fromisoformat(f"{since}T00:00:00")
        must.append(FieldCondition(key="filing_date", range=DatetimeRange(gte=dt)))
    return Filter(must=must)


def retrieve(
    ticker: str,
    query: str,
    *,
    doc_types: list[str] | None = None,
    sections: list[str] | None = None,
    since: str | None = None,
    k: int | None = None,
) -> list[Chunk]:
    cfg = rag_config()
    k = k or int(cfg.get("top_k", 8))
    rerank_enabled = bool(cfg.get("rerank_enabled", True))
    candidates = int(cfg.get("rerank_candidates", k * 3)) if rerank_enabled else k

    dense_vec = embed_dense([query])[0]
    sparse_vec = embed_sparse([query])[0]
    flt = _build_filter(ticker, doc_types, sections, since)

    client = get_qdrant()
    resp = client.query_points(
        collection_name=collection_name(),
        prefetch=[
            Prefetch(
                query=dense_vec,
                using=DENSE_VECTOR_NAME,
                filter=flt,
                limit=candidates,
            ),
            Prefetch(
                query=QdrantSparseVector(
                    indices=sparse_vec.indices, values=sparse_vec.values
                ),
                using=SPARSE_VECTOR_NAME,
                filter=flt,
                limit=candidates,
            ),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        limit=candidates,
        with_payload=True,
    )

    chunks: list[Chunk] = []
    for pt in resp.points:
        try:
            payload = ChunkPayload.model_validate(pt.payload)
        except Exception as e:  # noqa: BLE001
            log.warning("bad payload on point %s: %s", pt.id, e)
            continue
        chunks.append(Chunk(id=str(pt.id), score=float(pt.score or 0.0), payload=payload))

    if not chunks:
        return []
    if not rerank_enabled or len(chunks) <= k:
        return chunks[:k]

    reranked = _rerank(
        query,
        chunks,
        text_of=lambda c: c.payload.text,
        top_n=k,
    )
    return [Chunk(id=c.id, score=score, payload=c.payload) for c, score in reranked]


# --- LangGraph tool wrappers ---------------------------------------------------


def filings_search(
    ticker: str,
    query: str,
    *,
    doc_types: list[str] | None = None,
    sections: list[str] | None = None,
    since: str | None = None,
    k: int | None = None,
) -> list[Chunk]:
    """Retrieve relevant filing chunks for the Filings Specialist.

    Defaults: doc_types restricted to 10-K/10-Q/8-K/DEF 14A.
    """
    return retrieve(
        ticker=ticker,
        query=query,
        doc_types=doc_types or ["10-K", "10-Q", "8-K", "DEF 14A"],
        sections=sections,
        since=since,
        k=k,
    )


def transcript_search(
    ticker: str,
    query: str,
    *,
    since: str | None = None,
    speaker: str | None = None,
    k: int | None = None,
) -> list[Chunk]:
    """Retrieve relevant transcript chunks for the Earnings Specialist."""
    return retrieve(
        ticker=ticker,
        query=query,
        doc_types=["transcript"],
        sections=[speaker] if speaker else None,  # transcripts encode speaker in section/speaker
        since=since,
        k=k,
    )
