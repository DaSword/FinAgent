"""Portfolio Manager: bull/bear/evidence + constraints → decision + customer report.

LLM produces action/confidence/rationale/summary/key_risks. The position_sizer
tool deterministically computes size_pct from action + confidence + constraints.
The report payload is assembled and returned for the frontend.
"""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, Field

from backend.llm_utils import structured_call
from backend.state import FinagentState
from backend.tools.position_sizer import position_size

log = logging.getLogger(__name__)


class _PMDecision(BaseModel):
    action: Literal["BUY", "HOLD", "AVOID"] = Field(
        description="BUY if conviction warrants opening a position, AVOID if material downside risk, HOLD otherwise."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="0.5 = coin-flip, 0.7 = leaning, 0.85 = strong conviction. Anchor honestly.",
    )
    summary: str = Field(
        description="One- to two-sentence executive summary written for a non-technical customer."
    )
    rationale: str = Field(
        description="3-5 sentence rationale tying the decision to the strongest evidence items."
    )
    key_risks: list[str] = Field(
        description="Up to 3 short bullets — what would invalidate the call. Always include these even on BUY.",
        max_length=3,
    )


_SYSTEM = (
    "You are the portfolio manager in an equity-research multi-agent system. The analyst has "
    "produced bull/bear cases and an evidence ledger; the critic has signed off. Your job is to "
    "commit to a decision (BUY / HOLD / AVOID), a confidence level, a brief written rationale, "
    "and the top risks.\n\n"
    "Decision discipline:\n"
    "- BUY only if the bull case is concretely supported and risks are bounded by the user's tolerance.\n"
    "- AVOID when bear-case evidence is hard and the user's downside tolerance is breached.\n"
    "- HOLD when evidence is mixed or thin — do not force a call.\n"
    "- Calibrate confidence to evidence quality. Thin/missing buckets ⇒ lower confidence, not silence.\n"
    "- Respect the user's risk tolerance and horizon when framing rationale.\n"
    "- Do NOT pick a size — that is computed deterministically downstream."
)


def _format_evidence(evidence: list[dict]) -> str:
    lines = []
    for e in evidence[:30]:
        src = e.get("source_url") or e.get("source", "")
        conf = e.get("confidence")
        lines.append(f"- [{conf:.2f}] {e.get('claim','')}  ← {src}")
    return "\n".join(lines) or "(none)"


def portfolio_manager(state: FinagentState) -> FinagentState:
    bull = state.get("bull_case") or []
    bear = state.get("bear_case") or []
    evidence = state.get("evidence") or []
    constraints = state.get("user_constraints") or {}
    ticker = state.get("ticker") or "UNKNOWN"

    user_msg = (
        f"Ticker: {ticker}\n"
        f"User intent: {state.get('intent')}\n"
        f"User constraints: {constraints}\n"
        f"Critic notes: {state.get('critique','(none)')}\n\n"
        f"## Bull case\n- " + "\n- ".join(bull) + "\n\n"
        f"## Bear case\n- " + "\n- ".join(bear) + "\n\n"
        f"## Evidence ledger\n" + _format_evidence(evidence)
    )

    parsed = structured_call("portfolio_manager", _PMDecision, _SYSTEM, user_msg, temperature=0.2)
    if parsed is None:
        log.error("Portfolio manager LLM failed; emitting cautious HOLD.")
        decision = {
            "action": "HOLD",
            "size_pct": 0.0,
            "confidence": 0.0,
            "rationale": "Decision-engine error — defaulting to HOLD pending review.",
            "key_risks": ["LLM call failed; do not act on this output."],
            "report": {
                "summary": "Decision-engine error.",
                "bull_case": bull,
                "bear_case": bear,
                "evidence": evidence,
            },
        }
        return {"decision": decision}

    size_pct = position_size(
        action=parsed.action,
        confidence=parsed.confidence,
        risk_tolerance=constraints.get("risk_tolerance", "moderate"),
        max_position_pct=float(constraints.get("max_position_pct", 5.0)),
    )

    decision = {
        "action": parsed.action,
        "size_pct": size_pct,
        "confidence": round(parsed.confidence, 3),
        "rationale": parsed.rationale,
        "key_risks": list(parsed.key_risks),
        "report": {
            "summary": parsed.summary,
            "bull_case": bull,
            "bear_case": bear,
            "evidence": evidence,
        },
    }
    log.info(
        "PM decision: %s size=%.2f%% conf=%.2f",
        decision["action"], decision["size_pct"], decision["confidence"],
    )
    return {"decision": decision}
