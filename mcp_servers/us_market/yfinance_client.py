"""yfinance wrapper for US tickers."""
from __future__ import annotations

import asyncio
from typing import Any

import yfinance as yf  # type: ignore[import-untyped]

from mcp_servers.shared.errors import DataSourceError, NotFoundError


async def fetch_price_history(ticker: str, period: str = "3mo") -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.history(period=period, auto_adjust=False)
        if df.empty:
            raise NotFoundError(resource="price_history", identifier=ticker)
        return [
            {
                "date": idx.strftime("%Y-%m-%d"),
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": int(row["Volume"]),
            }
            for idx, row in df.iterrows()
        ]

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


async def fetch_financials_block(ticker: str, period: str = "annual") -> dict[str, Any]:
    def _sync() -> dict[str, Any]:
        t = yf.Ticker(ticker)
        df = t.income_stmt if period == "annual" else t.quarterly_income_stmt
        if df is None or df.empty:
            raise NotFoundError(resource="financials", identifier=ticker)
        out: dict[str, Any] = {}
        for col in df.columns:
            col_key = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
            out[col_key] = {str(k): (float(v) if v == v else None) for k, v in df[col].items()}
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e
