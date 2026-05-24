"""Ingestion orchestrator: fetch → parse → chunk → embed → upsert.

CLI:
    uv run python -m finagent.rag.ingest filings AAPL --forms 10-K,10-Q --limit 4
    uv run python -m finagent.rag.ingest backfill AAPL,MSFT,NVDA
"""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import uuid
from collections.abc import Iterable

from qdrant_client.models import PointStruct, SparseVector as QdrantSparseVector

from backend.config import rag_config
from backend.rag.chunk import TextChunk, chunk_section
from backend.rag.client import (
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    collection_name,
    ensure_collection,
    get_qdrant,
)
from backend.rag.embed import embed_dense, embed_sparse
from backend.rag.models import ChunkPayload, DocType
from backend.rag.sources import edgar

log = logging.getLogger(__name__)


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _already_ingested(accession_number: str) -> bool:
    """Idempotency: skip if any point exists with this accession_number."""
    client = get_qdrant()
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    flt = Filter(
        must=[
            FieldCondition(key="accession_number", match=MatchValue(value=accession_number))
        ]
    )
    count = client.count(collection_name=collection_name(), count_filter=flt, exact=False)
    return count.count > 0


def _upsert_chunks(
    payloads: list[ChunkPayload],
    chunk_texts: list[str],
) -> None:
    if not payloads:
        return
    cfg = rag_config()
    dense = embed_dense(chunk_texts, model=cfg.get("embed_model"))
    sparse = embed_sparse(chunk_texts)

    points = []
    for payload, d_vec, s_vec in zip(payloads, dense, sparse, strict=True):
        points.append(
            PointStruct(
                id=str(uuid.uuid4()),
                vector={
                    DENSE_VECTOR_NAME: d_vec,
                    SPARSE_VECTOR_NAME: QdrantSparseVector(
                        indices=s_vec.indices, values=s_vec.values
                    ),
                },
                payload=payload.model_dump(mode="json"),
            )
        )

    client = get_qdrant()
    client.upsert(collection_name=collection_name(), points=points, wait=True)


def _build_payloads_for_filing(
    ref: edgar.FilingRef,
    chunks_per_section: Iterable[tuple[edgar.SectionText, list[TextChunk]]],
) -> tuple[list[ChunkPayload], list[str]]:
    payloads: list[ChunkPayload] = []
    texts: list[str] = []
    ingested_at = _now_iso()
    for section_text, chunks in chunks_per_section:
        for ch in chunks:
            payloads.append(
                ChunkPayload(
                    ticker=ref.ticker,
                    doc_type=_doc_type(ref.form),
                    filing_date=ref.filing_date,
                    fiscal_period=ref.fiscal_period,
                    section=section_text.section,
                    speaker=None,
                    source_url=ref.filing_url,
                    accession_number=ref.accession_number,
                    chunk_index=ch.chunk_index,
                    text=ch.text,
                    ingested_at=ingested_at,
                )
            )
            texts.append(ch.text)
    return payloads, texts


def _doc_type(form: str) -> DocType:
    if form in ("10-K", "10-Q", "8-K", "DEF 14A"):
        return form  # type: ignore[return-value]
    raise ValueError(f"unsupported form for RAG: {form}")


def ingest_filing(ref: edgar.FilingRef, *, force: bool = False) -> int:
    """Ingest one filing. Returns number of chunks upserted (0 if skipped)."""
    ensure_collection()

    if not force and _already_ingested(ref.accession_number):
        log.info("skip %s %s %s (already ingested)", ref.ticker, ref.form, ref.accession_number)
        return 0

    cfg = rag_config()
    target = int(cfg.get("chunk_tokens", 800))
    overlap = int(cfg.get("chunk_overlap", 100))

    sections = edgar.fetch_filing_sections(ref)
    if not sections:
        log.warning("no sections found for %s %s", ref.ticker, ref.accession_number)
        return 0

    chunks_per_section = [
        (
            s,
            chunk_section(
                s.section, s.raw_item, s.text, target_tokens=target, overlap_tokens=overlap
            ),
        )
        for s in sections
    ]
    payloads, texts = _build_payloads_for_filing(ref, chunks_per_section)
    log.info(
        "ingest %s %s %s: %d sections → %d chunks",
        ref.ticker, ref.form, ref.accession_number, len(sections), len(payloads),
    )
    _upsert_chunks(payloads, texts)
    return len(payloads)


def ingest_ticker(
    ticker: str,
    *,
    forms: list[str] | None = None,
    limit: int = 5,
    force: bool = False,
) -> dict[str, int]:
    """Ingest the most recent `limit` filings of each form for a ticker."""
    refs = edgar.list_filings(ticker, forms=forms, limit=limit)
    counts: dict[str, int] = {}
    for ref in refs:
        n = ingest_filing(ref, force=force)
        counts[ref.accession_number] = n
    return counts


def _cli() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(prog="finagent.rag.ingest")
    sub = p.add_subparsers(dest="cmd", required=True)

    pf = sub.add_parser("filings", help="ingest filings for one ticker")
    pf.add_argument("ticker")
    pf.add_argument("--forms", default="10-K,10-Q", help="comma-separated forms")
    pf.add_argument("--limit", type=int, default=5)
    pf.add_argument("--force", action="store_true")

    pb = sub.add_parser("backfill", help="ingest filings for many tickers")
    pb.add_argument("tickers", help="comma-separated tickers")
    pb.add_argument("--forms", default="10-K,10-Q")
    pb.add_argument("--limit", type=int, default=4)

    args = p.parse_args()

    if args.cmd == "filings":
        forms = [s.strip() for s in args.forms.split(",") if s.strip()]
        counts = ingest_ticker(args.ticker.upper(), forms=forms, limit=args.limit, force=args.force)
        total = sum(counts.values())
        print(f"{args.ticker}: ingested {total} chunks across {len(counts)} filings")

    elif args.cmd == "backfill":
        forms = [s.strip() for s in args.forms.split(",") if s.strip()]
        for t in [s.strip().upper() for s in args.tickers.split(",") if s.strip()]:
            counts = ingest_ticker(t, forms=forms, limit=args.limit)
            total = sum(counts.values())
            print(f"{t}: {total} chunks / {len(counts)} filings")


if __name__ == "__main__":
    _cli()
