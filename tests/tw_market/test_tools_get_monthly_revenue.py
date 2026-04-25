"""Tests for the ``get_monthly_revenue`` MCP tool wrapper."""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import MonthlyRevenue
from mcp_servers.tw_market.tools import get_monthly_revenue


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_monthly_revenue_returns_n_points() -> None:
    rev = await get_monthly_revenue(ticker="2330.TW", n=24)
    assert isinstance(rev, MonthlyRevenue)
    assert rev.ticker == "2330.TW"
    assert 1 <= len(rev.points) <= 24
    assert rev.points[0].yoy_pct is not None
