"""TTL-aware cache + user-preference helpers built on LangGraph's BaseStore.

Namespaces (plan §6):
- Shared bucket cache: ("cache", <ticker>) / key=<bucket>
- Per-user preferences: ("user", <user_id>) / key="prefs"
- Per-user decision history: ("user", <user_id>, "decisions") / key=<ticker>:<isots>

The store is injected by the LangGraph runtime (Studio/dev/cloud) — node
functions receive it via the second positional arg or via `get_store()`.
For standalone CLI use we build an InMemoryStore in `compile_standalone()`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langgraph.store.base import BaseStore

from backend.config import ttl_for


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _ticker_key(ticker: str | list[str]) -> str:
    if isinstance(ticker, list):
        return ",".join(sorted(t.upper() for t in ticker))
    return str(ticker).upper()


# --- Shared bucket cache --------------------------------------------------


def cache_get(
    store: BaseStore,
    ticker: str | list[str],
    bucket: str,
    *,
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Return cached bucket data if present and within TTL, else None."""
    if force_refresh:
        return None
    item = store.get(("cache", _ticker_key(ticker)), bucket)
    if item is None:
        return None
    ttl = ttl_for(bucket)
    age = (_now_utc() - item.updated_at).total_seconds()
    if age > ttl:
        return None
    return dict(item.value)


def cache_put(
    store: BaseStore,
    ticker: str | list[str],
    bucket: str,
    value: dict[str, Any],
) -> None:
    """Stamp the cache. Updated_at is set by the store automatically."""
    payload = dict(value)
    payload.setdefault("_cached_at", _now_utc().isoformat())
    store.put(("cache", _ticker_key(ticker)), bucket, payload)


def cache_is_fresh(
    store: BaseStore,
    ticker: str | list[str],
    bucket: str,
) -> bool:
    return cache_get(store, ticker, bucket) is not None


# --- Per-user preferences -------------------------------------------------


def user_prefs_get(store: BaseStore, user_id: str) -> dict[str, Any]:
    item = store.get(("user", user_id), "prefs")
    return dict(item.value) if item else {}


def user_prefs_put(store: BaseStore, user_id: str, prefs: dict[str, Any]) -> None:
    store.put(("user", user_id), "prefs", dict(prefs))


# --- Per-user decision history -------------------------------------------


def decision_log(
    store: BaseStore,
    user_id: str,
    ticker: str | list[str],
    decision: dict[str, Any],
) -> None:
    key = f"{_ticker_key(ticker)}:{_now_utc().isoformat()}"
    store.put(("user", user_id, "decisions"), key, dict(decision))
