"""MCP tool implementations for us_market."""

from __future__ import annotations

from typing import Literal

from mcp_servers.shared.errors import DataSourceError

from .edgar_client import EdgarClient
from .schemas import (
    EarningsRelease,
    EarningsReleases,
    InsiderTrade,
    InsiderTrades,
    SecFiling,
    SecFilings,
    UsCompanyProfile,
    UsEtfHolding,
    UsEtfHoldings,
    UsFinancialPeriod,
    UsFinancials,
    UsPriceBar,
    UsPriceHistory,
)
from .yfinance_client import fetch_earnings_dates, fetch_financials_block
from .yfinance_client import fetch_etf_holdings as _yf_etf
from .yfinance_client import fetch_price_history as _yf_history


async def get_company_profile(ticker: str) -> UsCompanyProfile:
    async with EdgarClient() as client:
        sub = await client.fetch_submissions(ticker)
    raw_cik = sub.get("cik")
    if not raw_cik:
        raise DataSourceError(source="EDGAR", message="submissions payload missing cik")
    return UsCompanyProfile(
        ticker=ticker.upper(),
        name=sub.get("name", ""),
        cik=f"{int(raw_cik):010d}",
        sector=sub.get("sicDescription") or None,
        industry=None,
        website=sub.get("website") or None,
        summary=sub.get("description") or None,
    )


async def get_financials(
    ticker: str, period: Literal["annual", "quarterly"] = "annual"
) -> UsFinancials:
    """Fetch annual or quarterly income-statement financials for a US company via yfinance."""
    block = await fetch_financials_block(ticker, period=period)
    periods = [
        UsFinancialPeriod(period_end=k, line_items=v)
        for k, v in sorted(block.items(), reverse=True)
    ]
    return UsFinancials(ticker=ticker.upper(), period=period, periods=periods)


async def get_sec_filing(ticker: str, form_type: str, n: int = 4) -> SecFilings:
    """Fetch most recent SEC filings of a given form type for a US company.

    Supported form types: 10-K / 10-Q / 8-K / DEF 14A.
    """
    async with EdgarClient() as client:
        rows = await client.fetch_recent_filings(ticker, form_type=form_type, n=n)
    filings = [
        SecFiling(
            accession_number=r["accession_number"],
            form_type=r["form_type"],
            filed_date=r["filed_date"],
            period_of_report=r.get("period_of_report") or None,
            primary_document=r["primary_document"],
            primary_doc_url=r["primary_doc_url"],
        )
        for r in rows
    ]
    return SecFilings(ticker=ticker.upper(), form_type=form_type, filings=filings)


async def get_price_history(ticker: str, period: str = "3mo") -> UsPriceHistory:
    """Fetch daily OHLCV bars for a US ticker via yfinance."""
    bars_raw = await _yf_history(ticker, period=period)
    bars = [UsPriceBar(**b) for b in bars_raw]
    return UsPriceHistory(ticker=ticker.upper(), period=period, bars=bars)


async def get_etf_holdings(ticker: str) -> UsEtfHoldings:
    """Fetch top holdings of a US-listed ETF (e.g. VOO, VTI, QQQ) via yfinance.

    Note: yfinance only exposes top-10 holdings. For full constituents use the
    issuer's site.
    """
    rows = await _yf_etf(ticker)
    holdings = [UsEtfHolding(**r) for r in rows]
    return UsEtfHoldings(ticker=ticker.upper(), holdings=holdings)


async def get_insider_trades(ticker: str, n: int = 10) -> InsiderTrades:
    """Fetch most recent insider Form 4 filings for a US company.

    Returns filing metadata + URLs. Parsing the XML to extract buy/sell amounts
    is left to v2.
    """
    async with EdgarClient() as client:
        rows = await client.fetch_recent_filings(ticker, form_type="4", n=n)
    trades = [
        InsiderTrade(
            accession_number=r["accession_number"],
            filed_date=r["filed_date"],
            primary_doc_url=r["primary_doc_url"],
            insider_summary=None,
        )
        for r in rows
    ]
    return InsiderTrades(ticker=ticker.upper(), trades=trades)


async def get_earnings_press_release(ticker: str) -> EarningsReleases:
    """Fetch recent earnings dates with EPS estimate vs reported + surprise % for a US company.

    Note: full press release HTML/PDF is on the company's IR page; v2 will parse it.
    """
    rows = await fetch_earnings_dates(ticker, limit=8)
    releases = [
        EarningsRelease(
            date=r["date"],
            eps_estimate=r.get("eps_estimate"),
            eps_reported=r.get("eps_reported"),
            surprise_pct=r.get("surprise_pct"),
        )
        for r in rows
    ]
    return EarningsReleases(ticker=ticker.upper(), releases=releases)
