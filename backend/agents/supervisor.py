"""Supervisor: query → ticker, intent, constraints, research_plan + cache check.

Per plan §7.1: defaults from config.yaml, per-query overrides extracted by LLM.
Per plan §6: cache check on the long-term store drops fresh buckets from the
fanout, and the user can force a refresh by saying "current" / "today" / etc.
"""

from __future__ import annotations

import logging
from typing import Any

from langgraph.config import get_store
from pydantic import BaseModel, Field

from backend.config import default_user_constraints
from backend.llm_utils import structured_call
from backend.memory.store import cache_is_fresh
from backend.state import FinagentState

log = logging.getLogger(__name__)

ALL_BUCKETS = [
    "market_data",
    "fundamentals",
    "news_sentiment",
    "macro",
    "competitors",
    "insider",
]


class _ParsedQuery(BaseModel):
    ticker: str = Field(description="Primary ticker symbol, uppercase. Use 'UNKNOWN' if none.")
    additional_tickers: list[str] = Field(default_factory=list)
    intent: str = Field(description="One of: buy, hold, sell, explain, compare")
    constraint_overrides: dict[str, Any] = Field(
        default_factory=dict,
        description="Keys: risk_tolerance (conservative|moderate|aggressive), horizon_months (int), max_position_pct (float).",
    )
    buckets: list[str] = Field(
        description=(
            "Subset of: market_data, fundamentals, news_sentiment, macro, competitors, insider. "
            "Pick only what's needed to answer the query; default to all if it's a full decision question."
        )
    )
    force_refresh: list[str] = Field(
        default_factory=list,
        description="Buckets the user explicitly wants refreshed (e.g. 'today', 'right now', 'current').",
    )


_SYSTEM = (
    "You are the supervisor of an equity-research multi-agent system. Parse the user's query into "
    "a structured plan. Available research buckets:\n"
    " - market_data: quote, technicals (RSI/MACD/MAs), returns\n"
    " - fundamentals: financial statements, ratios, filings, earnings\n"
    " - news_sentiment: recent news + social sentiment\n"
    " - macro: interest rates, inflation, employment, geopolitical\n"
    " - competitors: peers, sector context\n"
    " - insider: insider transactions, institutional holdings\n"
    "Pick the SMALLEST set that answers the query. Full buy/sell/hold decisions need all six. "
    "A narrow 'what's the P/E?' needs only market_data + fundamentals. "
    "If the query says 'today', 'current', 'right now', 'latest', mark the corresponding buckets in force_refresh."
)


def _parse_query(query: str) -> _ParsedQuery | None:
    if not query:
        return None
    return structured_call("supervisor", _ParsedQuery, _SYSTEM, f"User query: {query}", temperature=0.0)


def supervisor(state: FinagentState) -> FinagentState:
    iteration = state.get("iteration", 0)

    # --- On critic-driven re-entry, only refresh buckets the critic flagged. ---
    if iteration > 0 and state.get("needs_research"):
        needs = state["needs_research"] or {}
        plan = [b for b in needs if b in ALL_BUCKETS]
        return {
            "research_plan": plan,
            "force_refresh": plan,  # critic-flagged → always refresh
            "iteration": iteration,
        }

    # --- First pass: parse the query. ---
    query = state.get("query", "")
    parsed = _parse_query(query)

    # Merge constraints: config defaults <- query overrides <- explicit state.
    constraints = default_user_constraints()
    if parsed:
        constraints.update({k: v for k, v in parsed.constraint_overrides.items() if v is not None})
    constraints.update(state.get("user_constraints") or {})

    if parsed:
        ticker: str | list[str] = (
            [parsed.ticker, *parsed.additional_tickers] if parsed.additional_tickers else parsed.ticker
        )
        intent = parsed.intent if parsed.intent in {"buy", "hold", "sell", "explain", "compare"} else "explain"
        plan = [b for b in (parsed.buckets or ALL_BUCKETS) if b in ALL_BUCKETS] or list(ALL_BUCKETS)
        force_refresh = [b for b in parsed.force_refresh if b in ALL_BUCKETS]
    else:
        log.warning("Supervisor LLM parse failed; falling back to state values + all buckets.")
        ticker = state.get("ticker") or "UNKNOWN"
        intent = state.get("intent") or "explain"
        plan = list(ALL_BUCKETS)
        force_refresh = []

    # --- Cache check: drop any bucket already fresh in the long-term store. ---
    store = None
    try:
        store = get_store()
    except Exception:  # noqa: BLE001
        log.debug("No store in runtime; skipping cache check")

    if store is not None and ticker and ticker != "UNKNOWN":
        filtered = []
        for b in plan:
            if b in force_refresh:
                filtered.append(b)
                continue
            if cache_is_fresh(store, ticker, b):
                log.info("Cache hit for %s/%s — skipping fanout", ticker, b)
                continue
            filtered.append(b)
        plan = filtered

    return {
        "ticker": ticker,
        "intent": intent,
        "user_constraints": constraints,
        "research_plan": plan,
        "force_refresh": force_refresh,
        "iteration": iteration,
    }
