"""Tests for the ``get_price_history`` MCP tool wrapper (yfinance-backed).

yfinance 0.2+ ships on top of ``curl_cffi`` (TLS impersonation via libcurl),
which vcrpy cannot intercept — VCR patches stdlib/urllib3, not libcurl. So
instead of cassettes, we monkeypatch ``yfinance.Ticker.history`` to return a
deterministic synthetic DataFrame. This keeps the test offline and stable.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd  # type: ignore[import-untyped]
import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.tw_market.schemas import PriceHistory
from mcp_servers.tw_market.tools import get_price_history

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _fake_history_df(rows: int = 60) -> pd.DataFrame:
    dates = pd.date_range(end="2026-04-24", periods=rows, freq="B")
    n = len(dates)
    base = 800.0
    return pd.DataFrame(
        {
            "Open": [base + i for i in range(n)],
            "High": [base + i + 5 for i in range(n)],
            "Low": [base + i - 5 for i in range(n)],
            "Close": [base + i + 1 for i in range(n)],
            "Volume": [10_000_000 + i * 1000 for i in range(n)],
        },
        index=dates,
    )


class _FakeTicker:
    def __init__(self, symbol: str, df: pd.DataFrame) -> None:
        self.symbol = symbol
        self._df = df

    def history(self, period: str, auto_adjust: bool) -> pd.DataFrame:
        return self._df


@pytest.fixture
def patch_yfinance(monkeypatch: MonkeyPatch) -> None:
    df = _fake_history_df(rows=63)

    def _factory(symbol: str) -> _FakeTicker:
        return _FakeTicker(symbol, df)

    monkeypatch.setattr(
        "mcp_servers.tw_market.yfinance_client.yf.Ticker", _factory
    )


@pytest.mark.asyncio
async def test_get_price_history_default_period(patch_yfinance: None) -> None:
    h = await get_price_history(ticker="2330.TW", period="3mo")
    assert isinstance(h, PriceHistory)
    assert h.ticker == "2330.TW"
    assert h.period == "3mo"
    assert len(h.bars) > 30
    bar = h.bars[0]
    assert bar.open > 0
    assert bar.close > 0
    assert bar.high >= bar.low
    assert bar.volume >= 0


@pytest.mark.asyncio
async def test_get_price_history_normalises_bare_ticker(
    patch_yfinance: None,
) -> None:
    h = await get_price_history(ticker="2330", period="3mo")
    assert h.ticker == "2330.TW"
    assert len(h.bars) > 0


@pytest.mark.asyncio
async def test_get_price_history_empty_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    empty_df = pd.DataFrame(
        columns=["Open", "High", "Low", "Close", "Volume"]
    )

    class _Empty:
        def history(self, period: str, auto_adjust: bool) -> pd.DataFrame:
            return empty_df

    monkeypatch.setattr(
        "mcp_servers.tw_market.yfinance_client.yf.Ticker", lambda _s: _Empty()
    )

    with pytest.raises(NotFoundError):
        await get_price_history(ticker="ZZZZ.TW", period="3mo")
