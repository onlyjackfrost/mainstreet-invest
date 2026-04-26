"""TWSE OpenAPI client. Free, no key required.

Endpoints reference: https://openapi.twse.com.tw/
"""

from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any, ClassVar

import httpx

from mcp_servers.shared.errors import DataSourceError, NotFoundError, RateLimitError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.logging import get_logger
from mcp_servers.shared.ratelimit import TokenBucket

log = get_logger("tw_market")
TWSE_BASE = "https://openapi.twse.com.tw/v1"


class TwseClient:
    """Async client for TWSE OpenAPI."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        self._bucket = TokenBucket(rate_per_second=3.0, capacity=3)

    async def __aenter__(self) -> TwseClient:
        self._client = await self._stack.enter_async_context(build_client(scope="tw_market"))
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    @staticmethod
    def _normalize_ticker(ticker: str) -> str:
        """Strip ``.TW`` / ``.TWO`` suffix because TWSE OpenAPI uses bare 4-digit codes."""
        return ticker.upper().replace(".TW", "").replace(".TWO", "")

    async def _get(self, path: str) -> list[dict[str, Any]]:
        assert self._client is not None, "use TwseClient as async context manager"
        await self._bucket.acquire()
        url = f"{TWSE_BASE}/{path}"
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise DataSourceError(source="TWSE", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="TWSE")
        if r.status_code != 200:
            raise DataSourceError(source="TWSE", message=f"HTTP {r.status_code}")
        data = r.json()
        if not isinstance(data, list):
            raise DataSourceError(source="TWSE", message="unexpected payload (not a list)")
        return data

    async def fetch_company_profile(self, ticker: str) -> dict[str, Any]:
        bare = self._normalize_ticker(ticker)
        # opendata/t187ap03_L returns all listed companies; we filter locally and cache
        rows = await self._get("opendata/t187ap03_L")
        for row in rows:
            if row.get("公司代號") == bare:
                return row
        raise NotFoundError(resource="ticker", identifier=ticker)

    # TWSE OpenAPI exposes income and balance sheet datasets but no
    # cash-flow statement. Verified empirically (2026-04): only ``_ci``
    # consolidated variants resolve; ``cashflow`` 302s. We surface a clear
    # error rather than silently degrade.
    _STATEMENT_DATASETS: ClassVar[dict[str, str]] = {
        "income": "opendata/t187ap06_L_ci",
        "balance": "opendata/t187ap07_L_ci",
    }

    async def fetch_financial_statements(
        self, ticker: str, statement_type: str, n: int = 8
    ) -> list[dict[str, Any]]:
        if statement_type == "cashflow":
            raise DataSourceError(
                source="TWSE",
                message="cashflow statements are not exposed by TWSE OpenAPI",
            )
        path = self._STATEMENT_DATASETS.get(statement_type)
        if not path:
            raise ValueError(f"unknown statement_type: {statement_type}")
        bare = self._normalize_ticker(ticker)
        rows = await self._get(path)
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="financial_statement", identifier=ticker)
        return filtered[:n]

    async def fetch_monthly_revenue(self, ticker: str, n: int = 24) -> list[dict[str, Any]]:
        """TWSE 月營收 (opendata/t187ap05_L). Returns most recent up to n months."""
        bare = self._normalize_ticker(ticker)
        rows = await self._get("opendata/t187ap05_L")
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="monthly_revenue", identifier=ticker)
        # TWSE returns newest month first; trim
        return filtered[:n]

    async def fetch_screener_universe(
        self,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Fetch (companies, latest_monthly_revenues) for the screener."""
        companies = await self._get("opendata/t187ap03_L")
        revenues = await self._get("opendata/t187ap05_L")
        return companies, revenues

    async def fetch_dividend_history(
        self, ticker: str, years: int = 10
    ) -> list[dict[str, Any]]:
        """TWSE 股利分派 (opendata/t187ap45_L).

        Note: like the other ``opendata/*`` datasets, this endpoint exposes only
        the most recent dividend resolution per company (typically a single
        row), so ``years`` caps the slice for forward-compatibility rather than
        actually returning N years of history.
        """
        bare = self._normalize_ticker(ticker)
        rows = await self._get("opendata/t187ap45_L")
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="dividend_history", identifier=ticker)
        return filtered[:years]
