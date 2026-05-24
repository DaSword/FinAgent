"""FRED macro indicators. Gracefully empty if FRED_API_KEY is unset."""

from __future__ import annotations

import logging
import os
from typing import Any

log = logging.getLogger(__name__)

DEFAULT_SERIES = {
    "10y_treasury": "DGS10",
    "fed_funds": "FEDFUNDS",
    "cpi_yoy": "CPIAUCSL",
    "unemployment": "UNRATE",
    "initial_claims": "ICSA",
}


def snapshot(series: dict[str, str] | None = None) -> dict[str, Any]:
    key = os.getenv("FRED_API_KEY")
    if not key:
        log.info("FRED_API_KEY unset — skipping FRED snapshot")
        return {}
    try:
        from fredapi import Fred

        fred = Fred(api_key=key)
    except Exception as e:  # noqa: BLE001
        log.warning("FRED client init failed: %s", e)
        return {}

    series = series or DEFAULT_SERIES
    out: dict[str, Any] = {}
    for label, sid in series.items():
        try:
            s = fred.get_series(sid).dropna()
            if s.empty:
                continue
            latest = float(s.iloc[-1])
            prev = float(s.iloc[-2]) if len(s) > 1 else None
            out[label] = {
                "series_id": sid,
                "latest": latest,
                "previous": prev,
                "delta": latest - prev if prev is not None else None,
                "as_of": str(s.index[-1].date()),
            }
        except Exception as e:  # noqa: BLE001
            log.warning("FRED series %s failed: %s", sid, e)
    return out
