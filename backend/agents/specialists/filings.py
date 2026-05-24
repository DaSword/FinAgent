"""Filings Specialist (Fundamentals sub-agent).

Given a ticker, intent, and any analyst follow-up questions:
  1. ensure_fresh: ingest 10-K/10-Q if stale.
  2. For each question, retrieve top-k chunks via `filings_search`.
  3. One batched LLM call grounds each extracted claim in a specific chunk id.
  4. Returns a list of evidence entries shaped for the analyst.
"""

from __future__ import annotations

import logging
from typing import Any

from langgraph.store.base import BaseStore
from pydantic import BaseModel, Field

from backend.llm_utils import structured_call
from backend.rag.models import Chunk
from backend.rag.refresh import ensure_fresh
from backend.rag.retrieve import filings_search

log = logging.getLogger(__name__)


# Canonical questions per intent. Follow-ups from the critic are appended.
_INTENT_QUESTIONS: dict[str, list[str]] = {
    "buy": [
        "What are the most significant disclosed risk factors that could impair the thesis?",
        "What does MD&A say about recent revenue and margin trends and forward outlook?",
        "What is the company's liquidity position and capital allocation policy?",
        "Are there material legal proceedings or contingent liabilities?",
    ],
    "sell": [
        "What concrete deterioration is described in MD&A (margins, cash flow, segment weakness)?",
        "Which risk factors are newly added or expanded vs prior filings?",
        "Are there material legal proceedings or unresolved staff comments?",
        "Are there debt covenants or liquidity constraints disclosed?",
    ],
    "hold": [
        "What does the most recent MD&A say about near-term outlook?",
        "What new risk factors appeared in the most recent filing?",
        "Has segment performance materially shifted?",
    ],
    "compare": [
        "How does this company describe its competitive positioning and moat?",
        "What segment-level performance is disclosed?",
        "What does MD&A say about pricing, customers, and supply chain?",
    ],
    "explain": [
        "What does this company do and how does it make money (per the Business section)?",
        "What are the disclosed risk factors most material to the thesis?",
        "What does the most recent MD&A say about results and outlook?",
        "What segment-level financial information is disclosed?",
    ],
}

_DEFAULT_QUESTIONS = _INTENT_QUESTIONS["explain"]
_PER_QUESTION_K = 4
_MAX_QUESTIONS = 6


def _questions_for(intent: str | None, follow_ups: list[str]) -> list[str]:
    base = _INTENT_QUESTIONS.get(intent or "", _DEFAULT_QUESTIONS)
    seen: set[str] = set()
    out: list[str] = []
    for q in list(follow_ups) + list(base):
        norm = q.strip().lower()
        if norm and norm not in seen:
            out.append(q.strip())
            seen.add(norm)
        if len(out) >= _MAX_QUESTIONS:
            break
    return out


def _dedupe_chunks(chunks: list[Chunk]) -> list[Chunk]:
    seen: set[str] = set()
    out: list[Chunk] = []
    for c in chunks:
        if c.id in seen:
            continue
        seen.add(c.id)
        out.append(c)
    return out


class _ExtractedClaim(BaseModel):
    claim: str = Field(description="One concrete factual claim grounded in the cited chunk.")
    chunk_id: str = Field(description="The exact `id` of the chunk supporting this claim.")
    confidence: float = Field(ge=0.0, le=1.0)


class _Extraction(BaseModel):
    claims: list[_ExtractedClaim] = Field(
        description="6-12 evidence claims across the supplied questions."
    )


def _format_chunks_for_prompt(chunks: list[Chunk]) -> str:
    out: list[str] = []
    for c in chunks:
        p = c.payload
        out.append(
            f"[chunk_id={c.id}] form={p.doc_type} filing_date={p.filing_date} "
            f"section={p.section} url={p.source_url}\n"
            f"{p.text.strip()[:1400]}"
        )
    return "\n\n---\n\n".join(out)


def _extract_evidence(
    ticker: str,
    questions: list[str],
    chunks: list[Chunk],
) -> list[dict[str, Any]]:
    if not chunks:
        return []
    system = (
        "You are the Filings Specialist in an equity-research multi-agent system. "
        "You are given research questions and SEC-filing chunks retrieved for those questions. "
        "Extract concrete factual claims that are DIRECTLY supported by the chunks. "
        "Every claim must cite the `chunk_id` it came from. Do not synthesize claims "
        "across chunks; one chunk → one or more claims grounded in its text. "
        "Use exact figures, period names, and qualifiers from the text. Be brief and concrete."
    )
    user = (
        f"Ticker: {ticker}\n\n"
        f"Questions ({len(questions)}):\n"
        + "\n".join(f"- {q}" for q in questions)
        + f"\n\nChunks ({len(chunks)}):\n\n"
        + _format_chunks_for_prompt(chunks)
    )
    parsed = structured_call("fundamentals", _Extraction, system, user, temperature=0.1)
    if parsed is None:
        log.warning("Filings Specialist extraction failed for %s", ticker)
        return []

    by_id: dict[str, Chunk] = {c.id: c for c in chunks}
    out: list[dict[str, Any]] = []
    for claim in parsed.claims:
        chunk = by_id.get(claim.chunk_id)
        if chunk is None:
            log.warning("dropping claim with unknown chunk_id %s", claim.chunk_id)
            continue
        out.append(
            {
                "claim": claim.claim,
                "source": chunk.cited_url,
                "source_url": chunk.cited_url,
                "confidence": float(claim.confidence),
                "section": chunk.payload.section,
                "doc_type": chunk.payload.doc_type,
                "filing_date": chunk.payload.filing_date,
            }
        )
    return out


def gather_filings_evidence(
    ticker: str,
    *,
    intent: str | None,
    follow_ups: list[str],
    store: BaseStore | None,
) -> dict[str, Any]:
    """Top-level entrypoint. Returns the bucket-payload shape:
        {"questions": [...], "items": [evidence dicts], "chunk_count": int}
    """
    questions = _questions_for(intent, follow_ups)

    try:
        ensure_fresh(store, ticker)
    except Exception as e:  # noqa: BLE001
        log.warning("ensure_fresh failed for %s: %s — proceeding with whatever is in Qdrant", ticker, e)

    all_chunks: list[Chunk] = []
    for q in questions:
        try:
            hits = filings_search(ticker, q, k=_PER_QUESTION_K)
        except Exception as e:  # noqa: BLE001
            log.warning("filings_search failed for %r: %s", q, e)
            continue
        all_chunks.extend(hits)

    deduped = _dedupe_chunks(all_chunks)
    log.info(
        "filings specialist: %s — %d questions → %d unique chunks",
        ticker, len(questions), len(deduped),
    )
    items = _extract_evidence(ticker, questions, deduped)
    return {
        "questions": questions,
        "items": items,
        "chunk_count": len(deduped),
    }
