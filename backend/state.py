"""Shared graph state. Mirrors plan §5."""

from typing import Literal, TypedDict

Intent = Literal["buy", "hold", "sell", "explain", "compare"]
RiskTolerance = Literal["conservative", "moderate", "aggressive"]
Action = Literal["BUY", "HOLD", "AVOID"]
BucketName = Literal[
    "market_data",
    "fundamentals",
    "news_sentiment",
    "macro",
    "competitors",
    "insider",
]


class UserConstraints(TypedDict, total=False):
    risk_tolerance: RiskTolerance
    horizon_months: int
    max_position_pct: float


class EvidenceItem(TypedDict, total=False):
    claim: str
    source: str
    source_url: str | None
    confidence: float


class Gap(TypedDict):
    bucket: str
    questions: list[str]


class Report(TypedDict, total=False):
    summary: str
    bull_case: list[str]
    bear_case: list[str]
    evidence: list[EvidenceItem]


class Decision(TypedDict, total=False):
    action: Action
    size_pct: float
    confidence: float
    rationale: str
    key_risks: list[str]
    report: Report


class FinagentState(TypedDict, total=False):
    # Inputs
    query: str
    ticker: str | list[str]
    intent: Intent
    user_constraints: UserConstraints

    # Plan & loop control
    research_plan: list[str]
    iteration: int
    needs_research: dict[str, list[str]]
    force_refresh: list[str]

    # Research buckets (each lead writes its own key)
    market_data: dict
    fundamentals: dict
    news_sentiment: dict
    macro: dict
    competitors: dict
    insider: dict

    # Synthesis
    bull_case: list[str]
    bear_case: list[str]
    evidence: list[EvidenceItem]

    # Validation
    critique: str
    gaps: list[Gap]
    critic_passed: bool

    # Decision (also the customer-facing report payload)
    decision: Decision
