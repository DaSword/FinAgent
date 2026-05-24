"""Reddit (PRAW) — recent mentions of a ticker. No-op if creds unset."""

from __future__ import annotations

import logging
import os
from typing import Any

log = logging.getLogger(__name__)

_SUBS = ["wallstreetbets", "stocks", "investing", "StockMarket"]


def mentions(ticker: str, limit: int = 20) -> list[dict[str, Any]]:
    cid = os.getenv("REDDIT_CLIENT_ID")
    csec = os.getenv("REDDIT_CLIENT_SECRET")
    ua = os.getenv("REDDIT_USER_AGENT", "finagent/0.1")
    if not (cid and csec):
        log.info("Reddit creds unset — skipping Reddit mentions")
        return []
    try:
        import praw

        r = praw.Reddit(client_id=cid, client_secret=csec, user_agent=ua)
        results: list[dict[str, Any]] = []
        for sub in _SUBS:
            for post in r.subreddit(sub).search(ticker.upper(), sort="new", time_filter="week", limit=limit // len(_SUBS) + 1):
                results.append(
                    {
                        "subreddit": sub,
                        "title": post.title,
                        "score": post.score,
                        "num_comments": post.num_comments,
                        "url": f"https://reddit.com{post.permalink}",
                        "created_utc": int(post.created_utc),
                    }
                )
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]
    except Exception as e:  # noqa: BLE001
        log.warning("Reddit fetch failed: %s", e)
        return []
