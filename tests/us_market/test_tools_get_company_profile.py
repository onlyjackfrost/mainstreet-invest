"""Tests for us_market.get_company_profile tool."""

from __future__ import annotations

import pytest

from mcp_servers.us_market.schemas import UsCompanyProfile
from mcp_servers.us_market.tools import get_company_profile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_company_profile_aapl() -> None:
    p = await get_company_profile(ticker="AAPL")
    assert isinstance(p, UsCompanyProfile)
    assert p.ticker == "AAPL"
    assert p.name
    assert p.cik == "0000320193"
