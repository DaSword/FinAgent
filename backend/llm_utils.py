"""Small LLM helpers shared by agents."""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from backend.llm import get_llm

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def structured_call(
    node: str,
    schema: type[T],
    system: str,
    user: str,
    *,
    temperature: float = 0.1,
) -> T | None:
    """Run a single structured-output call. Returns None on failure.

    Uses Pydantic schema via langchain's `with_structured_output`. If the
    provider doesn't support tool calling for structured output (some
    OpenRouter routes), falls back to manual JSON parsing.
    """
    llm = get_llm(node, temperature=temperature)
    messages = [SystemMessage(content=system), HumanMessage(content=user)]
    try:
        out = llm.with_structured_output(schema).invoke(messages)
        return out  # type: ignore[return-value]
    except Exception as e:  # noqa: BLE001
        log.warning("[%s] structured_output failed, falling back to JSON: %s", node, e)

    # Fallback: ask for JSON, parse manually.
    json_system = (
        system
        + "\n\nReturn ONLY valid JSON matching this schema (no markdown, no prose):\n"
        + json.dumps(schema.model_json_schema(), indent=2)
    )
    try:
        resp: AIMessage = llm.invoke([SystemMessage(content=json_system), HumanMessage(content=user)])
        text = resp.content if isinstance(resp.content, str) else ""
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.startswith("json"):
                text = text[4:]
        return schema.model_validate_json(text)
    except (ValidationError, json.JSONDecodeError, Exception) as e:  # noqa: BLE001
        log.error("[%s] fallback JSON parse failed: %s", node, e)
        return None


def summarize_bucket(node: str, label: str, data: dict[str, Any]) -> dict[str, Any]:
    """Ask the LLM to turn raw bucket data into bullets + sources + notes."""

    class BucketSummary(BaseModel):
        bullets: list[str]
        sources: list[str]
        notes: str = ""

    system = (
        f"You are the {label} research lead for an equity-research multi-agent system. "
        "Read the raw data and produce 3-7 concise factual bullets, plus a list of source URLs "
        "(or identifiers like 'yfinance', 'EDGAR') already present in the data, plus brief notes "
        "on what's missing or low-confidence. Do not invent data. Output only what is supported."
    )
    user = f"Raw data for the {label} bucket:\n\n{json.dumps(data, default=str)[:12000]}"
    parsed = structured_call(node, BucketSummary, system, user, temperature=0.1)
    if parsed is None:
        return {"bullets": [], "sources": [], "notes": "LLM summarization failed."}
    return parsed.model_dump()
