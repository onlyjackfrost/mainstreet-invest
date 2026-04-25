"""TWSE OpenAPI client. Free, no key required.

Endpoints reference: https://openapi.twse.com.tw/
"""

from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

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
