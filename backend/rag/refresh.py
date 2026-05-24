"""Lazy ingestion gate.

The store records when we last diffed EDGAR for a ticker; if older than
`edgar_refresh_seconds` (default 24h) we run `ingest_ticker` again before
the first retrieve.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from langgraph.store.base import BaseStore

from backend.config import rag_config
from backend.rag.ingest import ingest_ticker

log = logging.getLogger(__name__)

REFRESH_KEY = "_edgar_refresh_at"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _namespace(ticker: str) -> tuple[str, ...]:
    return ("cache", ticker.upper())


def _is_stale(store: BaseStore, ticker: str, ttl_seconds: int) -> bool:
    item = store.get(_namespace(ticker), REFRESH_KEY)
    if item is None:
        return True
    age = (_now() - item.updated_at).total_seconds()
    return age > ttl_seconds


def _stamp(store: BaseStore, ticker: str) -> None:
    store.put(_namespace(ticker), REFRESH_KEY, {"at": _now().isoformat()})


def ensure_fresh(
    store: BaseStore | None,
    ticker: str,
    *,
    forms: list[str] | None = None,
    limit: int = 4,
    force: bool = False,
) -> dict[str, int]:
    """Run `ingest_ticker` if the store timestamp is missing/stale. Returns counts.

    If `store` is None (CLI / no LangGraph runtime), always ingest. Idempotency
    at the chunk level still skips already-ingested accessions.
    """
    cfg = rag_config()
    ttl = int(cfg.get("edgar_refresh_seconds", 86400))
    forms = forms or ["10-K", "10-Q"]

    if store is None:
        log.info("ensure_fresh: no store, ingesting unconditionally for %s", ticker)
        return ingest_ticker(ticker, forms=forms, limit=limit, force=force)

    if not force and not _is_stale(store, ticker, ttl):
        log.info("ensure_fresh: %s within TTL, skipping ingest", ticker)
        return {}

    log.info("ensure_fresh: %s stale or new, running ingest", ticker)
    counts = ingest_ticker(ticker, forms=forms, limit=limit, force=force)
    _stamp(store, ticker)
    return counts
