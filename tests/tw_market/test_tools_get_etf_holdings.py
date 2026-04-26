"""Tests for the ``get_etf_holdings`` MCP tool wrapper (yfinance-backed).

TWSE OpenAPI does not expose ETF constituent holdings, so we source from
``yfinance.Ticker.funds_data.top_holdings`` (Yahoo's ``topHoldings``
quoteSummary module). yfinance's transport (``curl_cffi``) is invisible to
vcrpy, so - mirroring ``test_tools_get_price_history`` - we monkeypatch
``yf.Ticker`` with a fake whose ``funds_data.top_holdings`` returns a
deterministic synthetic DataFrame.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd  # type: ignore[import-untyped]
import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.tw_market.schemas import EtfHoldings
from mcp_servers.tw_market.tools import get_etf_holdings

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _fake_holdings_df(rows: int = 50) -> pd.DataFrame:
    """Build a synthetic ``top_holdings`` DataFrame.

    yfinance returns weights as 0..1 fractions indexed by Yahoo symbol with a
    ``Name`` and ``Holding Percent`` column - we mirror that shape.
    """
    symbols = [f"{2300 + i}.TW" for i in range(rows)]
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
    df = _fake_holdings_df(rows=50)

    def _factory(symbol: str) -> _FakeTicker:
        return _FakeTicker(symbol, df)

    monkeypatch.setattr(
        "mcp_servers.tw_market.yfinance_client.yf.Ticker", _factory
    )


@pytest.mark.asyncio
async def test_get_etf_holdings_0050(patch_yfinance: None) -> None:
    h = await get_etf_holdings(ticker="0050.TW")
    assert isinstance(h, EtfHoldings)
    assert h.ticker == "0050.TW"
    assert len(h.holdings) >= 30
    top = h.holdings[0]
    assert top.weight_pct > 0
    assert top.holding_ticker
    # Holdings are sorted descending by weight.
    weights = [x.weight_pct for x in h.holdings]
    assert weights == sorted(weights, reverse=True)


@pytest.mark.asyncio
async def test_get_etf_holdings_normalises_bare_ticker(
    patch_yfinance: None,
) -> None:
    h = await get_etf_holdings(ticker="0050")
    assert h.ticker == "0050.TW"
    assert len(h.holdings) >= 1


@pytest.mark.asyncio
async def test_get_etf_holdings_empty_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    empty_df = pd.DataFrame(columns=["Name", "Holding Percent"])

    class _Empty:
        funds_data = _FakeFundsData(empty_df)

    monkeypatch.setattr(
        "mcp_servers.tw_market.yfinance_client.yf.Ticker", lambda _s: _Empty()
    )

    with pytest.raises(NotFoundError):
        await get_etf_holdings(ticker="ZZZZ.TW")
