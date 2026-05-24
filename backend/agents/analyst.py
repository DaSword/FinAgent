"""Analyst: synthesize all research buckets into bull/bear/evidence ledger.

LLM-only — no new tool calls. Reads each bucket's bullets + raw, produces a
structured synthesis grounded in the cited sources.
"""

from __future__ import annotations

import json
import logging
import re

from pydantic import BaseModel, Field

from backend.llm_utils import structured_call
from backend.state import FinagentState

log = logging.getLogger(__name__)

_BUCKETS = ["market_data", "fundamentals", "news_sentiment", "macro", "competitors", "insider"]


class _EvidenceItem(BaseModel):
    claim: str
    source: str = Field(
        description=(
            "Concrete source — prefer a full URL when one exists in the research data "
            "(filing URLs from EDGAR `recent_filings[].url`, article URLs from `tavily_news[].url` "
            "or `finnhub_news[].url`, FRED series URLs `https://fred.stlouisfed.org/series/<id>`). "
            "Only fall back to a generic identifier ('yfinance', 'EDGAR', 'Reddit') if no URL is available."
        )
    )
    source_url: str | None = Field(
        default=None,
        description="If source is a URL, repeat it here; otherwise null. Lets the UI build a clickable chip.",
    )
    confidence: float = Field(ge=0.0, le=1.0)


class _Synthesis(BaseModel):
    bull_case: list[str] = Field(description="3-7 bullets making the case to own the stock")
    bear_case: list[str] = Field(description="3-7 bullets making the case to avoid the stock")
    evidence: list[_EvidenceItem] = Field(
        description="6-12 evidence items. Each ties a specific claim to a source from the research."
    )


_SYSTEM = (
    "You are the analyst in an equity-research multi-agent system. Synthesize the research buckets "
    "below into a balanced bull case, bear case, and evidence ledger.\n"
    "- Every evidence item must cite a source that ACTUALLY appears in the research data.\n"
    "- PREFER full URLs over generic identifiers. Filings have URLs in `recent_filings[].url`, "
    "news has URLs in `tavily_news[].url` and `finnhub_news[].url`, FRED series can link to "
    "https://fred.stlouisfed.org/series/<series_id>. Use 'yfinance'/'EDGAR'/'Reddit' as source "
    "only when no URL exists.\n"
    "- When you cite a URL in `source`, repeat it in `source_url` for the UI; otherwise leave `source_url` null.\n"
    "- Do not invent claims. If a bucket is empty, say so in the case it would affect.\n"
    "- Confidence should reflect data quality: hard numerical fact = 0.9, soft narrative = 0.4.\n"
    "- Keep bullets concrete: '14-day RSI is 68 (overbought territory)' not 'momentum is strong'."
)


_URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+")


def _extract_urls(payload: dict) -> list[str]:
    """Pull every URL hiding inside a bucket payload so the analyst sees them up-front."""
    blob = json.dumps(payload, default=str)
    return list(dict.fromkeys(_URL_RE.findall(blob)))[:25]  # dedupe, keep order, cap


def _filings_evidence_items(state: FinagentState) -> list[dict]:
    """Pull the Filings Specialist's pre-extracted, RAG-grounded evidence entries.

    These are pre-cited (URL with #section anchor) and high-confidence — seed
    them directly into the analyst's output evidence so we never lose them to
    LLM omission.
    """
    fundamentals_payload = state.get("fundamentals") or {}
    raw = fundamentals_payload.get("raw") or {}
    fe = raw.get("filings_evidence") or {}
    items = fe.get("items") or []
    return list(items)


def _bucket_brief(state: FinagentState) -> str:
    parts = []
    for b in _BUCKETS:
        payload = state.get(b)
        if not payload:
            parts.append(f"## {b}\n(not available — bucket skipped or empty)\n")
            continue
        bullets = payload.get("bullets") or []
        sources = payload.get("sources") or []
        notes = payload.get("notes") or ""
        urls = _extract_urls(payload)
        # Strip price_history from raw preview — it's hundreds of bars and not useful for synthesis.
        raw = {k: v for k, v in (payload.get("raw") or {}).items() if k != "price_history"}
        raw_preview = json.dumps(raw, default=str)[:3500]
        parts.append(
            f"## {b}\n"
            f"Bullets:\n- " + "\n- ".join(bullets) + "\n"
            f"Available URLs (USE THESE in `source` / `source_url` when citing this bucket):\n"
            + ("\n".join(f"  - {u}" for u in urls) if urls else "  (none)") + "\n"
            f"Generic sources: {sources}\n"
            f"Notes: {notes}\n"
            f"Raw (truncated, price_history omitted): {raw_preview}\n"
        )
    return "\n".join(parts)


def analyst(state: FinagentState) -> FinagentState:
    ticker = state.get("ticker") or "UNKNOWN"
    filings_items = _filings_evidence_items(state)
    filings_brief = ""
    if filings_items:
        filings_brief = (
            "\n## Pre-cited filings evidence (already RAG-grounded — do NOT re-cite, "
            "but use these claims when building the bull/bear cases):\n"
            + "\n".join(
                f"  - {it.get('claim','')}  [{it.get('source_url','')}]"
                for it in filings_items
            )
            + "\n"
        )

    user_msg = (
        f"Ticker: {ticker}\n"
        f"Intent: {state.get('intent')}\n"
        f"User constraints: {state.get('user_constraints')}\n"
        f"{filings_brief}\n"
        f"Research buckets:\n\n{_bucket_brief(state)}"
    )
    parsed = structured_call("analyst", _Synthesis, _SYSTEM, user_msg, temperature=0.2)
    if parsed is None:
        log.error("Analyst synthesis failed; emitting empty cases.")
        return {
            "bull_case": [],
            "bear_case": [],
            "evidence": [
                *filings_items,
                {"claim": "Analyst synthesis failed.", "source": "internal", "confidence": 0.0},
            ],
        }

    # Seed RAG-grounded items first, then append the LLM's synthesis evidence
    # (dedup by source_url so we don't double-cite the same chunk).
    seeded_urls = {it.get("source_url") for it in filings_items if it.get("source_url")}
    llm_items = [
        e.model_dump()
        for e in parsed.evidence
        if not (e.source_url and e.source_url in seeded_urls)
    ]
    return {
        "bull_case": parsed.bull_case,
        "bear_case": parsed.bear_case,
        "evidence": [*filings_items, *llm_items],
    }
