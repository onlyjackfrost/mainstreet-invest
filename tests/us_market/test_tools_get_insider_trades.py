"""Tests for the ``get_insider_trades`` tool (EDGAR Form 4)."""

from __future__ import annotations

import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.schemas import InsiderTrades
from mcp_servers.us_market.tools import get_insider_trades


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_insider_trades_aapl() -> None:
    t = await get_insider_trades(ticker="AAPL", n=10)
    assert isinstance(t, InsiderTrades)
    assert t.ticker == "AAPL"
    assert isinstance(t.trades, list)


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_insider_trades_unknown_ticker_raises() -> None:
    with pytest.raises(NotFoundError):
        await get_insider_trades(ticker="ZZZZQQQQ", n=1)
