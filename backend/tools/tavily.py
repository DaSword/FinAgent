"""Tavily web search — gracefully no-op if TAVILY_API_KEY is unset."""

from __future__ import annotations

import logging
import os
from typing import Any

log = logging.getLogger(__name__)


def search(query: str, *, max_results: int = 5, days: int | None = None) -> list[dict[str, Any]]:
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        log.info("TAVILY_API_KEY unset — skipping Tavily search")
        return []
    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=key)
        kwargs: dict[str, Any] = {"max_results": max_results, "search_depth": "basic"}
        if days is not None:
            kwargs["days"] = days
        resp = client.search(query, **kwargs)
        results = resp.get("results", []) if isinstance(resp, dict) else []
        return [
            {
                "title": r.get("title"),
                "url": r.get("url"),
                "content": r.get("content"),
                "score": r.get("score"),
            }
            for r in results
        ]
    except Exception as e:  # noqa: BLE001
        log.warning("Tavily search failed: %s", e)
        return []
