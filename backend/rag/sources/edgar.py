"""SEC EDGAR filings via edgartools.

Returns sections labeled with a stable short slug so retrieval can filter by
e.g. `section in ("risk_factors", "mdna")` regardless of form.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger(__name__)


# Canonical short slugs for common 10-K / 10-Q items.
# Anything not in this map falls back to `part_x_item_y`.
SECTION_SLUGS_10K: dict[str, str] = {
    "Part I, Item 1": "business",
    "Part I, Item 1A": "risk_factors",
    "Part I, Item 1B": "unresolved_staff_comments",
    "Part I, Item 2": "properties",
    "Part I, Item 3": "legal_proceedings",
    "Part II, Item 5": "market_for_equity",
    "Part II, Item 7": "mdna",
    "Part II, Item 7A": "quant_qual_risk",
    "Part II, Item 8": "financial_statements",
    "Part II, Item 9A": "controls_procedures",
}
SECTION_SLUGS_10Q: dict[str, str] = {
    "Part I, Item 1": "financial_statements",
    "Part I, Item 2": "mdna",
    "Part I, Item 3": "quant_qual_risk",
    "Part I, Item 4": "controls_procedures",
    "Part II, Item 1": "legal_proceedings",
    "Part II, Item 1A": "risk_factors",
    "Part II, Item 2": "unregistered_sales",
}


@dataclass
class FilingRef:
    ticker: str
    form: str  # "10-K", "10-Q", "8-K", "DEF 14A"
    accession_number: str  # "0000320193-26-000013"
    filing_date: str  # ISO date
    fiscal_period: str | None  # "FY2025", "Q3 2025"
    filing_url: str  # canonical document URL


@dataclass
class SectionText:
    section: str  # canonical slug
    raw_item: str  # original "Part I, Item 2" (or empty for non-itemed forms)
    text: str  # markdown


@lru_cache(maxsize=1)
def _set_identity() -> None:
    from edgar import set_identity

    ua = os.getenv("SEC_USER_AGENT")
    if not ua:
        raise RuntimeError("SEC_USER_AGENT is not set (check .env)")
    set_identity(ua)


def _slugify(item: str) -> str:
    s = item.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "section"


def _fiscal_period_for(filing) -> str | None:  # noqa: ANN001 — edgartools Filing
    try:
        period = getattr(filing, "period_of_report", None)
        if not period:
            return None
        return str(period)
    except Exception:  # noqa: BLE001
        return None


def list_filings(
    ticker: str,
    *,
    forms: list[str] | None = None,
    limit: int | None = None,
) -> list[FilingRef]:
    """List recent filings for a ticker, newest first."""
    _set_identity()
    from edgar import Company

    forms = forms or ["10-K", "10-Q"]
    company = Company(ticker)
    filings = company.get_filings(form=forms)
    if limit is not None:
        filings = filings.head(limit)

    out: list[FilingRef] = []
    for f in filings:
        out.append(
            FilingRef(
                ticker=ticker.upper(),
                form=str(f.form),
                accession_number=str(f.accession_no),
                filing_date=str(f.filing_date),
                fiscal_period=_fiscal_period_for(f),
                filing_url=str(f.filing_url),
            )
        )
    return out


def _slug_for(form: str, item: str) -> str:
    if form == "10-K":
        return SECTION_SLUGS_10K.get(item) or _slugify(item)
    if form == "10-Q":
        return SECTION_SLUGS_10Q.get(item) or _slugify(item)
    return _slugify(item)


def fetch_filing_sections(ref: FilingRef) -> list[SectionText]:
    """Pull a filing and return its section-labeled markdown.

    For 10-K / 10-Q: iterates the standard items (`Part X, Item Y`).
    For 8-K / DEF 14A: falls back to the whole document as a single section
    (those forms have a different item structure; refine later).
    """
    _set_identity()
    from edgar import Company

    company = Company(ref.ticker)
    filing = next(
        (
            f
            for f in company.get_filings(form=ref.form)
            if str(f.accession_no) == ref.accession_number
        ),
        None,
    )
    if filing is None:
        raise RuntimeError(
            f"Filing {ref.accession_number} not found for {ref.ticker} {ref.form}"
        )

    if ref.form not in {"10-K", "10-Q"}:
        # Single-section fallback for forms we haven't structured yet.
        text = filing.markdown() if hasattr(filing, "markdown") else str(filing)
        return [SectionText(section=_slugify(ref.form), raw_item="", text=text)]

    obj = filing.obj()
    out: list[SectionText] = []
    for item in obj.items:
        part, _, item_id = item.partition(",")
        part = part.strip()
        item_id = item_id.strip()
        if not (part and item_id):
            continue
        try:
            text = obj.get_item_with_part(part, item_id, markdown=True)
        except Exception as e:  # noqa: BLE001
            log.warning("skip %s %s: %s", ref.accession_number, item, e)
            continue
        if not text or not text.strip():
            continue
        out.append(
            SectionText(
                section=_slug_for(ref.form, item),
                raw_item=item,
                text=text,
            )
        )
    return out
