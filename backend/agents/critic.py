"""Critic: adversarial review of the analyst's synthesis.

Outputs:
- critique: short prose
- gaps: list[{bucket, questions}] for targeted re-research
- critic_passed: bool — go to portfolio_manager if True, loop back to supervisor if False
- needs_research: dict[bucket, list[questions]] consumed by supervisor on re-entry
- iteration: incremented so the loop has a stop condition

Hard cap on loops is enforced by graph.py (_after_critic).
"""

from __future__ import annotations

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field

from backend.llm_utils import structured_call
from backend.state import FinagentState

log = logging.getLogger(__name__)

BucketLit = Literal[
    "market_data", "fundamentals", "news_sentiment", "macro", "competitors", "insider"
]


class _Gap(BaseModel):
    bucket: BucketLit = Field(description="Which research bucket needs to dig further.")
    questions: list[str] = Field(
        description="Specific, focused follow-up questions. Max 3. Each ≤140 chars."
    )


class _Critique(BaseModel):
    critique: str = Field(description="2-4 sentence adversarial review pointing out the weakest links.")
    gaps: list[_Gap] = Field(
        default_factory=list,
        description=(
            "Concrete data gaps that would meaningfully change the decision if filled. "
            "If the synthesis is sound, leave empty."
        ),
    )
    passed: bool = Field(
        description=(
            "True if the synthesis is solid enough to make a decision (no critical gaps), "
            "False if at least one of the gaps would materially change the recommendation."
        )
    )


_SYSTEM = (
    "You are an adversarial critic in an equity-research multi-agent system. Your job is to "
    "find the holes in the analyst's bull/bear cases and evidence ledger BEFORE the portfolio "
    "manager commits to a decision.\n\n"
    "Apply these tests:\n"
    "1. Are key claims supported by cited evidence? Or are they hand-wavy?\n"
    "2. Are there missing buckets (empty news, no macro, no insider data) that the user's "
    "intent actually requires?\n"
    "3. Are bull and bear cases balanced, or is one side cherry-picking?\n"
    "4. Are there obvious contradictions across buckets that nobody reconciled?\n"
    "5. Are any low-confidence evidence items load-bearing for the recommendation?\n\n"
    "A gap is worth flagging ONLY if filling it could meaningfully change the action or sizing. "
    "Don't loop on cosmetic issues. If the synthesis is good enough to act on, pass and move on.\n\n"
    "When you flag a gap, write SPECIFIC follow-up questions a research bucket can answer with one or two tool calls — "
    "not 'analyze the news more,' but 'what was the headline of the most recent 8-K filing and "
    "did it discuss segment revenue?'"
)


def _format_evidence(evidence: list[dict]) -> str:
    lines = []
    for e in evidence[:30]:
        src = e.get("source", "")
        url = e.get("source_url") or ""
        conf = e.get("confidence")
        lines.append(f"- [{conf:.2f}] {e.get('claim','')}  ← {src} {url}")
    return "\n".join(lines) or "(none)"


def critic(state: FinagentState) -> FinagentState:
    iteration = state.get("iteration", 0)
    user_msg = (
        f"Ticker: {state.get('ticker')}\n"
        f"Intent: {state.get('intent')}\n"
        f"Constraints: {state.get('user_constraints')}\n"
        f"Iteration: {iteration} (the loop is capped — only flag gaps you really need filled)\n\n"
        f"## Bull case\n- " + "\n- ".join(state.get("bull_case") or []) + "\n\n"
        f"## Bear case\n- " + "\n- ".join(state.get("bear_case") or []) + "\n\n"
        f"## Evidence ledger\n" + _format_evidence(state.get("evidence") or []) + "\n\n"
        f"## Bucket summaries (one-line each)\n"
        + "\n".join(
            f"- {b}: {len((state.get(b) or {}).get('bullets') or [])} bullets, "
            f"notes={(state.get(b) or {}).get('notes','')[:120]!r}"
            for b in [
                "market_data", "fundamentals", "news_sentiment",
                "macro", "competitors", "insider",
            ]
        )
    )
    parsed = structured_call("critic", _Critique, _SYSTEM, user_msg, temperature=0.2)

    if parsed is None:
        log.error("Critic LLM failed; passing through to portfolio_manager.")
        return {
            "critique": "Critic failed; proceeding without adversarial review.",
            "gaps": [],
            "critic_passed": True,
            "needs_research": {},
            "iteration": iteration + 1,
        }

    # Defensive: empty gaps means nothing to do — must pass to avoid infinite loop.
    passed = parsed.passed if parsed.gaps else True
    needs_research: dict[str, list[str]] = {}
    if not passed:
        for g in parsed.gaps:
            needs_research.setdefault(g.bucket, []).extend(g.questions[:3])

    log.info(
        "Critic iter=%d passed=%s gaps=%s",
        iteration + 1,
        passed,
        json.dumps({k: len(v) for k, v in needs_research.items()}),
    )

    return {
        "critique": parsed.critique,
        "gaps": [g.model_dump() for g in parsed.gaps],
        "critic_passed": passed,
        "needs_research": needs_research,
        "iteration": iteration + 1,
    }
