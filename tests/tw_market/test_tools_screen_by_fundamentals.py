"""Tests for the ``screen_by_fundamentals`` MCP tool wrapper."""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import ScreenerResult
from mcp_servers.tw_market.tools import screen_by_fundamentals


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_screen_min_yoy_revenue() -> None:
    res = await screen_by_fundamentals(min_latest_monthly_yoy_pct=20.0, limit=10)
    assert isinstance(res, ScreenerResult)
    assert len(res.hits) <= 10
    for h in res.hits:
        assert h.latest_yoy_pct is not None
        assert h.latest_yoy_pct >= 20.0
