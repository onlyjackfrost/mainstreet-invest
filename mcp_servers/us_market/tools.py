"""MCP tool implementations for us_market."""
from __future__ import annotations

from mcp_servers.shared.errors import DataSourceError

from .edgar_client import EdgarClient
from .schemas import UsCompanyProfile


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
