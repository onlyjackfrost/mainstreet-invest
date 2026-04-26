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


async def fetch_etf_holdings(ticker: str) -> list[dict[str, Any]]:
    """Fetch top-holdings list for an ETF from Yahoo Finance.

    TWSE OpenAPI does not expose ETF constituent holdings (verified 2026-04 by
    enumerating the swagger.json spec; only fund metadata in ``opendata/t187ap47_L``
    and ETF dollar-cost-average ranks in ``ETFReport/ETFRank`` are available, no
    constituent feed). We therefore fall back to ``yfinance.Ticker.funds_data``
    which proxies Yahoo's ``topHoldings`` quoteSummary module.

    Caveat: Yahoo only exposes the top ~10 holdings, not the full constituent
    list (0050 has ~50). For full ETF transparency, use the issuer's published
    holdings file directly (e.g. yuantaetfs.com), which is out of scope here.

    Args:
        ticker: Yahoo-style symbol (e.g. ``"0050.TW"``).

    Raises:
        NotFoundError: Yahoo returned no holdings (unknown / non-ETF ticker).
        DataSourceError: Any other upstream failure.
    """

    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        try:
            df = t.funds_data.top_holdings
        except Exception as e:
            raise DataSourceError(source="yfinance", message=str(e)) from e
        if df is None or df.empty:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        rows: list[dict[str, Any]] = []
        for symbol, row in df.iterrows():
            rows.append(
                {
                    "holding_ticker": str(symbol),
                    "name": str(row.get("Name", "")),
                    # Yahoo exposes weight as a 0..1 fraction; normalise to %.
                    "weight_pct": float(row.get("Holding Percent", 0.0)) * 100.0,
                }
            )
        return rows

    try:
        return await asyncio.to_thread(_sync)
    except (NotFoundError, DataSourceError):
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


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
