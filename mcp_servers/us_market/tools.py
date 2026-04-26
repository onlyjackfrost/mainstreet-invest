"""MCP tool implementations for us_market."""
from __future__ import annotations

from typing import Literal

from mcp_servers.shared.errors import DataSourceError

from .edgar_client import EdgarClient
from .schemas import UsCompanyProfile, UsFinancialPeriod, UsFinancials
from .yfinance_client import fetch_financials_block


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
