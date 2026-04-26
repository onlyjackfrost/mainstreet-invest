"""Tests for the ``get_financials`` MCP tool wrapper (yfinance-backed).

yfinance 0.2+ ships on top of ``curl_cffi`` (TLS impersonation via libcurl),
which vcrpy cannot intercept — VCR patches stdlib/urllib3, not libcurl. So
instead of cassettes, we monkeypatch ``yfinance.Ticker`` to expose
deterministic synthetic income statement DataFrames whose columns are pandas
Timestamps (report period_end) and rows are line items.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd  # type: ignore[import-untyped]
import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.schemas import UsFinancials
from mcp_servers.us_market.tools import get_financials

if TYPE_CHECKING:
    from _pytest.monkeypatch import MonkeyPatch


def _fake_income_stmt(periods: int = 4, freq: str = "annual") -> pd.DataFrame:
    if freq == "annual":
        cols = pd.to_datetime(
            ["2024-09-30", "2023-09-30", "2022-09-30", "2021-09-30"][:periods]
        )
    else:
        cols = pd.to_datetime(
            [
                "2024-12-31",
                "2024-09-30",
                "2024-06-30",
                "2024-03-31",
            ][:periods]
        )
    line_items = ["Total Revenue", "Cost Of Revenue", "Gross Profit", "Net Income"]
    data = {
        col: [100.0 + i * 10 + j for j in range(len(line_items))]
        for i, col in enumerate(cols)
    }
    return pd.DataFrame(data, index=line_items)


class _FakeTicker:
    def __init__(
        self,
        symbol: str,
        annual: pd.DataFrame,
        quarterly: pd.DataFrame,
    ) -> None:
        self.symbol = symbol
        self.income_stmt = annual
        self.quarterly_income_stmt = quarterly


@pytest.fixture
def patch_yfinance(monkeypatch: MonkeyPatch) -> None:
    annual = _fake_income_stmt(periods=4, freq="annual")
    quarterly = _fake_income_stmt(periods=4, freq="quarterly")

    def _factory(symbol: str) -> _FakeTicker:
        return _FakeTicker(symbol, annual, quarterly)

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", _factory
    )


@pytest.mark.asyncio
async def test_get_financials_aapl_annual(patch_yfinance: None) -> None:
    f = await get_financials(ticker="AAPL", period="annual")
    assert isinstance(f, UsFinancials)
    assert f.ticker == "AAPL"
    assert f.period == "annual"
    assert len(f.periods) == 4
    # sorted descending by period_end
    period_ends = [p.period_end for p in f.periods]
    assert period_ends == sorted(period_ends, reverse=True)
    p = f.periods[0]
    assert p.period_end == "2024-09-30"
    assert p.line_items
    assert "Total Revenue" in p.line_items


@pytest.mark.asyncio
async def test_get_financials_quarterly(patch_yfinance: None) -> None:
    f = await get_financials(ticker="aapl", period="quarterly")
    assert f.ticker == "AAPL"
    assert f.period == "quarterly"
    assert len(f.periods) == 4
    assert f.periods[0].period_end == "2024-12-31"


@pytest.mark.asyncio
async def test_get_financials_empty_raises_not_found(
    monkeypatch: MonkeyPatch,
) -> None:
    empty = pd.DataFrame()

    class _Empty:
        income_stmt = empty
        quarterly_income_stmt = empty

    monkeypatch.setattr(
        "mcp_servers.us_market.yfinance_client.yf.Ticker", lambda _s: _Empty()
    )

    with pytest.raises(NotFoundError):
        await get_financials(ticker="ZZZZ", period="annual")
