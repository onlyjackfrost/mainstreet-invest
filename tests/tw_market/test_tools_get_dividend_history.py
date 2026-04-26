"""Tests for the ``get_dividend_history`` MCP tool wrapper."""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import DividendHistory
from mcp_servers.tw_market.tools import get_dividend_history


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_dividend_history() -> None:
    h = await get_dividend_history(ticker="2330.TW", years=10)
    assert isinstance(h, DividendHistory)
    assert h.ticker == "2330.TW"
    assert len(h.events) >= 1
    e = h.events[0]
    assert e.year >= 2014
    assert e.cash_dividend_per_share is not None
