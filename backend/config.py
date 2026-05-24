"""Config loader — config.yaml is the single source of truth for defaults."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    with _CONFIG_PATH.open() as f:
        return yaml.safe_load(f) or {}


def default_user_constraints() -> dict[str, Any]:
    return dict(load_config().get("user_constraints", {}))


def ttl_for(bucket: str) -> int:
    """Cache TTL in seconds for a research bucket. Falls back to 6h."""
    ttls = load_config().get("ttls", {})
    key_map = {
        "market_data": "market_data_quote",
        "fundamentals": "fundamentals",
        "news_sentiment": "news",
        "macro": "macro",
        "competitors": "competitors",
        "insider": "insider",
    }
    return int(ttls.get(key_map.get(bucket, bucket), 6 * 3600))


def critic_max_extra_iterations() -> int:
    return int(load_config().get("critic", {}).get("max_extra_iterations", 2))


def rag_config() -> dict[str, Any]:
    return dict(load_config().get("rag", {}))
