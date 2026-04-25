"""MCP tool implementations for tw_market."""

from __future__ import annotations

from .schemas import CompanyProfile
from .twse_client import TwseClient


async def get_company_profile(ticker: str) -> CompanyProfile:
    """Fetch company profile (name, industry, listing date) for a TW listed company.

    Args:
        ticker: 4-digit TW ticker, optionally with ``.TW``/``.TWO`` suffix
            (e.g. ``"2330"`` or ``"2330.TW"``).
    """
    async with TwseClient() as client:
        row = await client.fetch_company_profile(ticker)
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return CompanyProfile(
        ticker=canonical.upper(),
        name_zh=str(row.get("公司名稱", "")),
        name_en=(str(row["英文簡稱"]) if row.get("英文簡稱") else None),
        industry=str(row.get("產業別", "")),
        listing_date=(str(row["上市日期"]) if row.get("上市日期") else None),
        website=(str(row["公司網址"]) if row.get("公司網址") else None),
    )
