"""yfinance wrapper for TW tickers.

yfinance is a synchronous library that hits Yahoo Finance directly (not TWSE).
We wrap calls in ``asyncio.to_thread`` to avoid blocking the event loop and
normalise output into plain dicts so the tool layer stays free of pandas.
"""

from __future__ import annotations

import asyncio
from typing import Any

import yfinance as yf  # type: ignore[import-untyped]

from mcp_servers.shared.errors import DataSourceError, NotFoundError


async def fetch_price_history(ticker: str, period: str = "3mo") -> list[dict[str, Any]]:
    """Fetch OHLCV daily bars for ``ticker`` over ``period`` from Yahoo Finance.

    Args:
        ticker: Yahoo-style symbol (e.g. ``"2330.TW"``).
        period: yfinance period string (``"1mo"``, ``"3mo"``, ``"6mo"``,
            ``"1y"``, ``"2y"``, ``"5y"``, ``"10y"``, ``"ytd"``, ``"max"``).

    Raises:
        NotFoundError: Yahoo returned an empty frame (unknown ticker).
        DataSourceError: Any other upstream failure.
    """

    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.history(period=period, auto_adjust=False)
        if df.empty:
            raise NotFoundError(resource="price_history", identifier=ticker)
        bars: list[dict[str, Any]] = []
        for idx, row in df.iterrows():
            bars.append(
                {
                    "date": idx.strftime("%Y-%m-%d"),
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": int(row["Volume"]),
                }
            )
        return bars

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e
