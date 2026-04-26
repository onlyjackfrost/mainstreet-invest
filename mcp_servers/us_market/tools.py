"""MCP tool implementations for us_market."""
from __future__ import annotations

from .edgar_client import EdgarClient
from .schemas import UsCompanyProfile


async def get_company_profile(ticker: str) -> UsCompanyProfile:
    async with EdgarClient() as client:
        sub = await client.fetch_submissions(ticker)
    return UsCompanyProfile(
        ticker=ticker.upper(),
        name=sub.get("name", ""),
        cik=f"{int(sub.get('cik', 0)):010d}",
        sector=sub.get("sicDescription") or None,
        industry=None,
        website=sub.get("website") or None,
        summary=sub.get("description") or None,
    )
