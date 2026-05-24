"""yfinance helpers — quote, technicals, fundamentals, peers.

Free, keyless. Network failures bubble up as empty dicts so the bucket
can keep going.
"""

from __future__ import annotations

import logging
from typing import Any

import yfinance as yf
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator
from ta.volatility import AverageTrueRange

log = logging.getLogger(__name__)


def _safe(fn, default=None):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        log.warning("yfinance call failed: %s", e)
        return default


def quote_and_technicals(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    hist = _safe(lambda: t.history(period="1y", auto_adjust=True))
    out: dict[str, Any] = {
        "symbol": ticker.upper(),
        "name": info.get("shortName") or info.get("longName"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "market_cap": info.get("marketCap"),
        "pe_trailing": info.get("trailingPE"),
        "pe_forward": info.get("forwardPE"),
        "dividend_yield": info.get("dividendYield"),
        "beta": info.get("beta"),
        "52w_high": info.get("fiftyTwoWeekHigh"),
        "52w_low": info.get("fiftyTwoWeekLow"),
        "currency": info.get("currency"),
    }
    if hist is not None and len(hist) > 50:
        close = hist["Close"]
        out["last_price"] = float(close.iloc[-1])
        out["return_30d_pct"] = float((close.iloc[-1] / close.iloc[-21] - 1) * 100) if len(close) > 22 else None
        out["return_90d_pct"] = float((close.iloc[-1] / close.iloc[-63] - 1) * 100) if len(close) > 64 else None
        out["return_1y_pct"] = float((close.iloc[-1] / close.iloc[0] - 1) * 100)
        out["rsi_14"] = _safe(lambda: float(RSIIndicator(close, window=14).rsi().iloc[-1]))
        macd = _safe(lambda: MACD(close))
        if macd is not None:
            out["macd"] = float(macd.macd().iloc[-1])
            out["macd_signal"] = float(macd.macd_signal().iloc[-1])
        out["sma_50"] = _safe(lambda: float(SMAIndicator(close, 50).sma_indicator().iloc[-1]))
        out["sma_200"] = _safe(lambda: float(SMAIndicator(close, 200).sma_indicator().iloc[-1]))
        atr = _safe(lambda: AverageTrueRange(hist["High"], hist["Low"], close, 14).average_true_range().iloc[-1])
        if atr is not None:
            out["atr_14"] = float(atr)
    return out


def price_history(ticker: str, period: str = "1y") -> list[dict[str, Any]]:
    """OHLC daily bars for the frontend chart (lightweight-charts format)."""
    t = yf.Ticker(ticker)
    hist = _safe(lambda: t.history(period=period, auto_adjust=True))
    if hist is None or hist.empty:
        return []
    rows: list[dict[str, Any]] = []
    for ts, r in hist.iterrows():
        rows.append(
            {
                "time": ts.strftime("%Y-%m-%d"),
                "open": float(r["Open"]),
                "high": float(r["High"]),
                "low": float(r["Low"]),
                "close": float(r["Close"]),
                "volume": int(r["Volume"]) if not _isnan(r["Volume"]) else 0,
            }
        )
    return rows


def _isnan(x) -> bool:
    try:
        return x != x  # NaN != NaN
    except Exception:  # noqa: BLE001
        return False


def fundamentals_snapshot(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    fin = _safe(lambda: t.financials)
    bs = _safe(lambda: t.balance_sheet)
    cf = _safe(lambda: t.cashflow)
    out: dict[str, Any] = {
        "symbol": ticker.upper(),
        "revenue_ttm": info.get("totalRevenue"),
        "gross_margin": info.get("grossMargins"),
        "operating_margin": info.get("operatingMargins"),
        "profit_margin": info.get("profitMargins"),
        "roa": info.get("returnOnAssets"),
        "roe": info.get("returnOnEquity"),
        "debt_to_equity": info.get("debtToEquity"),
        "current_ratio": info.get("currentRatio"),
        "free_cashflow": info.get("freeCashflow"),
        "ev_to_ebitda": info.get("enterpriseToEbitda"),
        "price_to_book": info.get("priceToBook"),
        "earnings_growth": info.get("earningsGrowth"),
        "revenue_growth": info.get("revenueGrowth"),
    }
    if fin is not None and not fin.empty:
        out["latest_income_period"] = str(fin.columns[0].date()) if hasattr(fin.columns[0], "date") else str(fin.columns[0])
    if bs is not None and not bs.empty:
        out["latest_balance_period"] = str(bs.columns[0].date()) if hasattr(bs.columns[0], "date") else str(bs.columns[0])
    if cf is not None and not cf.empty:
        out["latest_cashflow_period"] = str(cf.columns[0].date()) if hasattr(cf.columns[0], "date") else str(cf.columns[0])
    return out


def earnings_snapshot(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    cal = _safe(lambda: t.calendar) or {}
    out: dict[str, Any] = {}
    if isinstance(cal, dict):
        out["next_earnings_date"] = str(cal.get("Earnings Date")) if cal.get("Earnings Date") else None
        out["eps_estimate"] = cal.get("Earnings Average")
    hist = _safe(lambda: t.earnings_history)
    if hist is not None and not hist.empty:
        recent = hist.tail(4).to_dict("records")
        out["recent_earnings"] = recent
    return out


def sector_and_peers(ticker: str) -> dict[str, Any]:
    t = yf.Ticker(ticker)
    info = _safe(lambda: t.info, {}) or {}
    return {
        "symbol": ticker.upper(),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "country": info.get("country"),
        "summary": info.get("longBusinessSummary"),
    }


def institutional_holders(ticker: str) -> list[dict[str, Any]]:
    t = yf.Ticker(ticker)
    df = _safe(lambda: t.institutional_holders)
    if df is None or df.empty:
        return []
    return df.head(10).to_dict("records")
