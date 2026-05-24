"""Finnhub — news, sentiment, insider, peers. Skips if FINNHUB_API_KEY unset."""

from __future__ import annotations

import logging
import os
from datetime import date, timedelta
from typing import Any

log = logging.getLogger(__name__)


def _client():
    key = os.getenv("FINNHUB_API_KEY")
    if not key:
        return None
    try:
        import finnhub

        return finnhub.Client(api_key=key)
    except Exception as e:  # noqa: BLE001
        log.warning("finnhub client init failed: %s", e)
        return None


def company_news(ticker: str, days: int = 14, limit: int = 15) -> list[dict[str, Any]]:
    c = _client()
    if c is None:
        return []
    today = date.today()
    try:
        items = c.company_news(ticker.upper(), _from=str(today - timedelta(days=days)), to=str(today))
    except Exception as e:  # noqa: BLE001
        log.warning("finnhub news failed: %s", e)
        return []
    return [
        {
            "headline": x.get("headline"),
            "url": x.get("url"),
            "source": x.get("source"),
            "datetime": x.get("datetime"),
            "summary": x.get("summary"),
        }
        for x in items[:limit]
    ]


def sentiment(ticker: str) -> dict[str, Any]:
    c = _client()
    if c is None:
        return {}
    try:
        return c.news_sentiment(ticker.upper()) or {}
    except Exception as e:  # noqa: BLE001
        log.warning("finnhub sentiment failed: %s", e)
        return {}


def insider_transactions(ticker: str, days: int = 90) -> list[dict[str, Any]]:
    c = _client()
    if c is None:
        return []
    today = date.today()
    try:
        resp = c.stock_insider_transactions(ticker.upper(), str(today - timedelta(days=days)), str(today))
    except Exception as e:  # noqa: BLE001
        log.warning("finnhub insider failed: %s", e)
        return []
    return (resp or {}).get("data", [])[:25]


def peers(ticker: str) -> list[str]:
    c = _client()
    if c is None:
        return []
    try:
        return list(c.company_peers(ticker.upper()) or [])[:10]
    except Exception as e:  # noqa: BLE001
        log.warning("finnhub peers failed: %s", e)
        return []
