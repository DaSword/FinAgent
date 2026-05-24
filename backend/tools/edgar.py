"""SEC EDGAR — keyless, but requires a UA string identifying the caller."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

log = logging.getLogger(__name__)
_BASE = "https://data.sec.gov"
_TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"


def _ua() -> str:
    return os.getenv("SEC_USER_AGENT") or "finagent demo@example.com"


def _headers() -> dict[str, str]:
    return {"User-Agent": _ua(), "Accept-Encoding": "gzip, deflate"}


_TICKER_CACHE: dict[str, str] = {}


def cik_for(ticker: str) -> str | None:
    ticker_u = ticker.upper()
    if ticker_u in _TICKER_CACHE:
        return _TICKER_CACHE[ticker_u]
    try:
        r = httpx.get(_TICKER_MAP_URL, headers=_headers(), timeout=10)
        r.raise_for_status()
        for entry in r.json().values():
            cik = str(entry["cik_str"]).zfill(10)
            _TICKER_CACHE[entry["ticker"].upper()] = cik
        return _TICKER_CACHE.get(ticker_u)
    except Exception as e:  # noqa: BLE001
        log.warning("EDGAR ticker lookup failed: %s", e)
        return None


def recent_filings(ticker: str, limit: int = 10) -> list[dict[str, Any]]:
    """List the most recent filings (10-K, 10-Q, 8-K, Form 4 etc.)."""
    cik = cik_for(ticker)
    if not cik:
        return []
    try:
        r = httpx.get(f"{_BASE}/submissions/CIK{cik}.json", headers=_headers(), timeout=15)
        r.raise_for_status()
        sub = r.json()
    except Exception as e:  # noqa: BLE001
        log.warning("EDGAR submissions fetch failed: %s", e)
        return []

    recent = sub.get("filings", {}).get("recent", {})
    rows: list[dict[str, Any]] = []
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accs = recent.get("accessionNumber", [])
    docs = recent.get("primaryDocument", [])
    for i in range(min(limit, len(forms))):
        acc_no = accs[i].replace("-", "")
        rows.append(
            {
                "form": forms[i],
                "filing_date": dates[i],
                "accession": accs[i],
                "url": f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_no}/{docs[i]}",
            }
        )
    return rows


def insider_form4(ticker: str, limit: int = 10) -> list[dict[str, Any]]:
    return [f for f in recent_filings(ticker, limit=50) if f["form"] in ("4", "4/A")][:limit]
