"""Tests for the us_market ``get_earnings_press_release`` MCP tool wrapper.

yfinance ships on top of ``curl_cffi`` which vcrpy cannot intercept, so we
monkeypatch ``yf.Ticker`` with a fake whose ``get_earnings_dates`` returns a
deterministic synthetic DataFrame (including NaN values to exercise
``_safe_float``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.schemas import EarningsReleases
from mcp_servers.us_market.tools import get_earnings_press_release

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _fake_earnings_df() -> pd.DataFrame:
    """Build a synthetic ``get_earnings_dates`` DataFrame.

    Columns mirror what yfinance returns: ``EPS Estimate``, ``Reported EPS``,
    ``Surprise(%)``. Index is a ``DatetimeIndex`` of earnings dates. The most
    recent (future) row has NaN reported EPS / surprise to exercise
    ``_safe_float``.
    """
    idx = pd.DatetimeIndex(
        [
            pd.Timestamp("2025-04-30"),
            pd.Timestamp("2025-01-30"),
            pd.Timestamp("2024-10-31"),
            pd.Timestamp("2024-08-01"),
        ],
        name="Earnings Date",
    )
    return pd.DataFrame(
        {
            "EPS Estimate": [1.50, 2.35, 1.60, 1.35],
            "Reported EPS": [np.nan, 2.40, 1.64, 1.40],
            "Surprise(%)": [np.nan, 2.13, 2.50, 3.70],
        },
        index=idx,
    )


class _FakeTicker:
    def __init__(self, symbol: str, df: pd.DataFrame) -> None:
        self.symbol = symbol
        self._df = df

    def get_earnings_dates(self, limit: int = 8) -> pd.DataFrame:
        return self._df.head(limit)


@pytest.fixture
def patch_yfinance(monkeypatch: MonkeyPatch) -> None:
    df = _fake_earnings_df()

    def _factory(symbol: str) -> _FakeTicker:
        return _FakeTicker(symbol, df)

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", _factory
    )


@pytest.mark.asyncio
async def test_get_earnings_press_release_aapl(patch_yfinance: None) -> None:
    res = await get_earnings_press_release(ticker="AAPL")
    assert isinstance(res, EarningsReleases)
    assert res.ticker == "AAPL"
    assert len(res.releases) == 4

    # Most recent row has NaN reported EPS / surprise -> None
    upcoming = res.releases[0]
    assert upcoming.date == "2025-04-30"
    assert upcoming.eps_estimate == pytest.approx(1.50)
    assert upcoming.eps_reported is None
    assert upcoming.surprise_pct is None

    # A reported row should have all numeric fields populated
    reported = res.releases[1]
    assert reported.date == "2025-01-30"
    assert reported.eps_estimate == pytest.approx(2.35)
    assert reported.eps_reported == pytest.approx(2.40)
    assert reported.surprise_pct == pytest.approx(2.13)


@pytest.mark.asyncio
async def test_get_earnings_press_release_uppercases_ticker(
    patch_yfinance: None,
) -> None:
    res = await get_earnings_press_release(ticker="aapl")
    assert res.ticker == "AAPL"


@pytest.mark.asyncio
async def test_get_earnings_press_release_empty_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    empty_df = pd.DataFrame(
        columns=["EPS Estimate", "Reported EPS", "Surprise(%)"]
    )

    class _Empty:
        def get_earnings_dates(self, limit: int = 8) -> pd.DataFrame:
            return empty_df

    def _factory(_symbol: str) -> Any:
        return _Empty()

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", _factory
    )

    with pytest.raises(NotFoundError):
        await get_earnings_press_release(ticker="ZZZZ")
