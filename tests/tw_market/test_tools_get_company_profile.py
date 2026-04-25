"""Tests for the ``get_company_profile`` MCP tool wrapper."""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import CompanyProfile
from mcp_servers.tw_market.tools import get_company_profile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_company_profile_returns_typed() -> None:
    profile = await get_company_profile(ticker="2330.TW")
    assert isinstance(profile, CompanyProfile)
    assert profile.ticker == "2330.TW"
    assert profile.name_zh
    assert profile.industry
