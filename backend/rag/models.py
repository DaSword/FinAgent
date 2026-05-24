"""Pydantic models for RAG payloads and retrieval results."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

DocType = Literal["10-K", "10-Q", "8-K", "DEF 14A", "transcript"]


class ChunkPayload(BaseModel):
    """The payload we store on every Qdrant point. Mirrors rag_plan.md §3."""

    ticker: str
    doc_type: DocType
    filing_date: str  # ISO date; also call_date for transcripts
    fiscal_period: str | None = None  # "FY2025", "Q3 2025"
    section: str  # "risk_factors", "mdna", "qa", "prepared_remarks", ...
    speaker: str | None = None  # transcripts only
    source_url: str  # EDGAR accession URL or transcript URL
    accession_number: str | None = None  # filings only; idempotent re-ingest key
    chunk_index: int
    text: str
    ingested_at: str  # ISO timestamp


class Chunk(BaseModel):
    """A retrieval result. `score` is whatever the last stage (rerank or RRF) returned."""

    id: str
    score: float
    payload: ChunkPayload

    @property
    def cited_url(self) -> str:
        """URL with section anchor for the evidence ledger."""
        return f"{self.payload.source_url}#{self.payload.section}"


class SparseVector(BaseModel):
    indices: list[int] = Field(default_factory=list)
    values: list[float] = Field(default_factory=list)
