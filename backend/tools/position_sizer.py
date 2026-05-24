"""Deterministic position sizing — half-Kelly with risk-tolerance scaling and caps.

Inputs from the PM (action, confidence) + user constraints (risk_tolerance,
max_position_pct) → a single size_pct in [0, max_position_pct].

Math (plan §3, "Kelly-lite / fixed-fractional"):
    p   = confidence (probability the bull case plays out)
    b   = assumed reward:risk ratio (we use 1.0 — symmetric)
    f*  = (p*b - (1-p)) / b = 2p - 1  for b=1
    size = max(0, half_kelly = f*/2) × risk_scale × 100, then clamped to max_position_pct

Risk-tolerance scaling: conservative 0.5×, moderate 1.0×, aggressive 1.5×.
HOLD and AVOID always return 0 — they don't dictate new entries.
"""

from __future__ import annotations

from typing import Literal

Action = Literal["BUY", "HOLD", "AVOID"]
RiskTolerance = Literal["conservative", "moderate", "aggressive"]

_RISK_SCALE = {"conservative": 0.5, "moderate": 1.0, "aggressive": 1.5}


def position_size(
    *,
    action: Action,
    confidence: float,
    risk_tolerance: RiskTolerance = "moderate",
    max_position_pct: float = 5.0,
) -> float:
    if action != "BUY":
        return 0.0
    p = max(0.0, min(1.0, float(confidence)))
    full_kelly = max(0.0, 2 * p - 1)  # b = 1 assumption
    half_kelly_pct = full_kelly * 0.5 * 100
    scale = _RISK_SCALE.get(risk_tolerance, 1.0)
    sized = half_kelly_pct * scale
    return round(min(sized, float(max_position_pct)), 2)
