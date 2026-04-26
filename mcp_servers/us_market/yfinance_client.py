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


async def fetch_etf_holdings(ticker: str) -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        # yfinance exposes top-10 ETF holdings on .funds_data.top_holdings
        fd = getattr(t, "funds_data", None)
        if fd is None:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        try:
            df = fd.top_holdings
        except Exception as e:
            raise NotFoundError(resource="etf_holdings", identifier=ticker) from e
        if df is None or df.empty:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        out: list[dict[str, Any]] = []
        for sym, row in df.iterrows():
            out.append(
                {
                    "holding_ticker": str(sym),
                    "name": str(row.get("Name", "")) or None,
                    "weight_pct": float(row.get("Holding Percent", 0.0)) * 100,
                }
            )
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


async def fetch_earnings_dates(ticker: str, limit: int = 8) -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.get_earnings_dates(limit=limit)
        if df is None or df.empty:
            raise NotFoundError(resource="earnings_dates", identifier=ticker)
        out: list[dict[str, Any]] = []
        for idx, row in df.iterrows():
            out.append(
                {
                    "date": idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx),
                    "eps_estimate": _safe_float(row.get("EPS Estimate")),
                    "eps_reported": _safe_float(row.get("Reported EPS")),
                    "surprise_pct": _safe_float(row.get("Surprise(%)")),
                }
            )
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


def _safe_float(v: Any) -> float | None:
    try:
        if v is None or v != v:  # NaN
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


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
