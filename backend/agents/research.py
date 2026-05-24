"""Research bucket leads. Each lead fetches with real tools, caches results,
and produces an LLM-summarized payload {bullets, sources, notes, raw}.
"""

from __future__ import annotations

import logging
from typing import Callable

from langgraph.config import get_store

from backend.agents.specialists.filings import gather_filings_evidence
from backend.llm_utils import summarize_bucket
from backend.memory.store import cache_get, cache_put
from backend.state import FinagentState
from backend.tools import edgar, finnhub, fred, reddit, tavily, yf

log = logging.getLogger(__name__)


def _first_ticker(state: FinagentState) -> str:
    t = state.get("ticker")
    if isinstance(t, list):
        return t[0] if t else "UNKNOWN"
    return str(t or "UNKNOWN")


def _is_force(state: FinagentState, bucket: str) -> bool:
    return bucket in (state.get("force_refresh") or [])


def _follow_up_questions(state: FinagentState, bucket: str) -> list[str]:
    needs = state.get("needs_research") or {}
    return list(needs.get(bucket, []))


def _run_bucket(
    state: FinagentState,
    bucket: str,
    label: str,
    fetch: Callable[[str], dict],
) -> FinagentState:
    ticker = _first_ticker(state)
    store = None
    try:
        store = get_store()
    except Exception:  # noqa: BLE001
        pass

    if store is not None and not _is_force(state, bucket):
        cached = cache_get(store, ticker, bucket)
        if cached is not None:
            log.info("[%s] using cached payload for %s", bucket, ticker)
            return {bucket: cached}

    raw = fetch(ticker)
    follow_ups = _follow_up_questions(state, bucket)
    extra_label = label + (f" (focus follow-ups: {follow_ups})" if follow_ups else "")
    summary = summarize_bucket(bucket, extra_label, raw)
    payload = {**summary, "raw": raw, "ticker": ticker}

    if store is not None:
        cache_put(store, ticker, bucket, payload)

    return {bucket: payload}


# ---- per-bucket fetchers ----


def _fetch_market_data(ticker: str) -> dict:
    return {
        "quote_technicals": yf.quote_and_technicals(ticker),
        "price_history": yf.price_history(ticker, period="1y"),
    }


def _fetch_fundamentals(ticker: str) -> dict:
    return {
        "snapshot": yf.fundamentals_snapshot(ticker),
        "earnings": yf.earnings_snapshot(ticker),
        "recent_filings": edgar.recent_filings(ticker, limit=10),
    }


def _fetch_news_sentiment(ticker: str) -> dict:
    return {
        "tavily_news": tavily.search(f"{ticker} stock news last 7 days", max_results=8, days=7),
        "finnhub_news": finnhub.company_news(ticker, days=14),
        "finnhub_sentiment": finnhub.sentiment(ticker),
        "reddit_mentions": reddit.mentions(ticker, limit=15),
    }


def _fetch_macro(ticker: str) -> dict:  # ticker arg unused but keeps signature consistent
    return {
        "fred": fred.snapshot(),
        "current_events": tavily.search("US macro outlook this week interest rates inflation", max_results=5, days=3),
    }


def _fetch_competitors(ticker: str) -> dict:
    sp = yf.sector_and_peers(ticker)
    return {
        "sector_and_peers": sp,
        "finnhub_peers": finnhub.peers(ticker),
        "competitor_articles": tavily.search(f"{ticker} competitors comparison", max_results=4),
    }


def _fetch_insider(ticker: str) -> dict:
    return {
        "finnhub_insider": finnhub.insider_transactions(ticker, days=90),
        "form4_filings": edgar.insider_form4(ticker, limit=10),
        "institutional_holders": yf.institutional_holders(ticker),
    }


# ---- node entry points ----


def market_data(state: FinagentState) -> FinagentState:
    return _run_bucket(state, "market_data", "Market Data", _fetch_market_data)


def fundamentals(state: FinagentState) -> FinagentState:
    ticker = _first_ticker(state)
    intent = state.get("intent")
    follow_ups = _follow_up_questions(state, "fundamentals")
    store = None
    try:
        store = get_store()
    except Exception:  # noqa: BLE001
        pass

    # Run the Filings Specialist outside the cached path so RAG evidence
    # tracks new analyst follow-ups even when other fundamentals data is cached.
    rag_payload = gather_filings_evidence(
        ticker, intent=intent, follow_ups=follow_ups, store=store
    )

    def _fetch(t: str) -> dict:
        return {**_fetch_fundamentals(t), "filings_evidence": rag_payload}

    return _run_bucket(state, "fundamentals", "Fundamentals", _fetch)


def news_sentiment(state: FinagentState) -> FinagentState:
    return _run_bucket(state, "news_sentiment", "News & Sentiment", _fetch_news_sentiment)


def macro(state: FinagentState) -> FinagentState:
    return _run_bucket(state, "macro", "Macro & Geopolitical", _fetch_macro)


def competitors(state: FinagentState) -> FinagentState:
    return _run_bucket(state, "competitors", "Competitors", _fetch_competitors)


def insider(state: FinagentState) -> FinagentState:
    return _run_bucket(state, "insider", "Insider & Institutional", _fetch_insider)
