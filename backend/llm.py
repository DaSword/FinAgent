"""OpenRouter client. Single place to read env + swap models per-node.

Usage:
    from backend.llm import get_llm
    llm = get_llm("supervisor")
    resp = llm.invoke("hello")

Per-node overrides via env (all optional):
    MODEL_SUPERVISOR, MODEL_ANALYST, MODEL_CRITIC, MODEL_PORTFOLIO_MANAGER,
    MODEL_MARKET_DATA, MODEL_FUNDAMENTALS, MODEL_NEWS_SENTIMENT,
    MODEL_MACRO, MODEL_COMPETITORS, MODEL_INSIDER
Fallback: OPENROUTER_MODEL.
"""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4-pro"


def _model_for(node: str) -> str:
    env_key = f"MODEL_{node.upper()}"
    return os.getenv(env_key) or os.getenv("OPENROUTER_MODEL") or DEFAULT_MODEL


@lru_cache(maxsize=32)
def get_llm(
    node: str = "default",
    *,
    temperature: float = 0.2,
    max_tokens: int | None = None,
) -> ChatOpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set (check .env)")

    return ChatOpenAI(
        model=_model_for(node),
        api_key=api_key,
        base_url=os.getenv("OPENROUTER_BASE_URL", DEFAULT_BASE_URL),
        temperature=temperature,
        max_tokens=max_tokens,
        default_headers={
            # OpenRouter attribution headers (optional but recommended).
            "HTTP-Referer": os.getenv("OPENROUTER_REFERER", "https://github.com/finagent"),
            "X-Title": os.getenv("OPENROUTER_TITLE", "finagent"),
        },
    )
