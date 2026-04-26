"""Tests for the us_market ``get_etf_holdings`` MCP tool wrapper.

yfinance ships on top of ``curl_cffi`` which vcrpy cannot intercept, so -
mirroring ``test_tools_get_price_history`` - we monkeypatch ``yf.Ticker`` with
a fake whose ``funds_data.top_holdings`` returns a deterministic synthetic
DataFrame.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd  # type: ignore[import-untyped]
import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.schemas import UsEtfHoldings
from mcp_servers.us_market.tools import get_etf_holdings

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _fake_holdings_df(rows: int = 10) -> pd.DataFrame:
    """Build a synthetic ``top_holdings`` DataFrame.

    yfinance returns weights as 0..1 fractions indexed by Yahoo symbol with a
    ``Name`` and ``Holding Percent`` column.
    """
    symbols = [f"SYM{i}" for i in range(rows)]
    weights = [max(0.001, 0.5 / (i + 1)) for i in range(rows)]
    return pd.DataFrame(
        {
            "Name": [f"Holding {i}" for i in range(rows)],
            "Holding Percent": weights,
        },
        index=pd.Index(symbols, name="Symbol"),
    )


class _FakeFundsData:
    def __init__(self, df: pd.DataFrame) -> None:
        self.top_holdings = df


class _FakeTicker:
    def __init__(self, symbol: str, df: pd.DataFrame) -> None:
        self.symbol = symbol
        self.funds_data = _FakeFundsData(df)


@pytest.fixture
def patch_yfinance(monkeypatch: MonkeyPatch) -> None:
    df = _fake_holdings_df(rows=10)

    def _factory(symbol: str) -> _FakeTicker:
        return _FakeTicker(symbol, df)

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", _factory
    )


@pytest.mark.asyncio
async def test_get_etf_holdings_voo(patch_yfinance: None) -> None:
    h = await get_etf_holdings(ticker="VOO")
    assert isinstance(h, UsEtfHoldings)
    assert h.ticker == "VOO"
    assert len(h.holdings) >= 5
    for holding in h.holdings:
        assert holding.holding_ticker
        assert 0.0 <= holding.weight_pct <= 100.0


@pytest.mark.asyncio
async def test_get_etf_holdings_uppercases_ticker(
    patch_yfinance: None,
) -> None:
    h = await get_etf_holdings(ticker="voo")
    assert h.ticker == "VOO"
    assert len(h.holdings) >= 1


@pytest.mark.asyncio
async def test_get_etf_holdings_empty_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    empty_df = pd.DataFrame(columns=["Name", "Holding Percent"])

    class _Empty:
        funds_data = _FakeFundsData(empty_df)

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", lambda _s: _Empty()
    )

    with pytest.raises(NotFoundError):
        await get_etf_holdings(ticker="ZZZZ")


@pytest.mark.asyncio
async def test_get_etf_holdings_missing_funds_data_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    class _NoFundsData:
        funds_data = None

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker",
        lambda _s: _NoFundsData(),
    )

    with pytest.raises(NotFoundError):
        await get_etf_holdings(ticker="AAPL")
