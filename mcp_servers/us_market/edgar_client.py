"""SEC EDGAR client. Free; requires User-Agent."""
from __future__ import annotations

import os
from contextlib import AsyncExitStack
from typing import Any

import httpx

from mcp_servers.shared.errors import DataSourceError, NotFoundError, RateLimitError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.logging import get_logger
from mcp_servers.shared.ratelimit import TokenBucket

log = get_logger("us_market")
EDGAR_BASE = "https://data.sec.gov"
EDGAR_WWW = "https://www.sec.gov"
# SEC requires an identifying User-Agent with a reachable contact. The default
# project UA does not include one and triggers 403 from the Akamai edge, so we
# override it at the client layer for EDGAR-bound requests. Operators should
# set ``EDGAR_CONTACT_EMAIL`` to a real address before deploying beyond local
# development; the ``.local`` placeholder is for tests/dev only.
_EDGAR_CONTACT = os.environ.get("EDGAR_CONTACT_EMAIL", "contact@mainstreet-invest.local")
EDGAR_USER_AGENT = f"mainstreet-invest/0.1.0 {_EDGAR_CONTACT}"


class EdgarClient:
    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        # SEC asks <=10 req/s sustained; we stay under.
        self._bucket = TokenBucket(rate_per_second=8.0, capacity=8)
        self._ticker_to_cik: dict[str, str] | None = None

    async def __aenter__(self) -> EdgarClient:
        self._client = await self._stack.enter_async_context(build_client(scope="us_market"))
        # SEC's edge rejects the default project UA; override with a contactful UA.
        self._client.headers["User-Agent"] = EDGAR_USER_AGENT
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    async def _get_json(self, url: str) -> Any:
        assert self._client is not None, "use EdgarClient as async context manager"
        await self._bucket.acquire()
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise DataSourceError(source="EDGAR", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="EDGAR")
        if r.status_code == 404:
            raise NotFoundError(resource="edgar_url", identifier=url)
        if r.status_code != 200:
            raise DataSourceError(source="EDGAR", message=f"HTTP {r.status_code}")
        return r.json()

    async def _load_ticker_index(self) -> dict[str, str]:
        if self._ticker_to_cik is None:
            data = await self._get_json(f"{EDGAR_WWW}/files/company_tickers.json")
            self._ticker_to_cik = {
                row["ticker"].upper(): f"{int(row['cik_str']):010d}" for row in data.values()
            }
        return self._ticker_to_cik

    async def resolve_cik(self, ticker: str) -> str:
        idx = await self._load_ticker_index()
        cik = idx.get(ticker.upper())
        if not cik:
            raise NotFoundError(resource="ticker", identifier=ticker)
        return cik

    async def fetch_submissions(self, ticker: str) -> dict[str, Any]:
        cik = await self.resolve_cik(ticker)
        result = await self._get_json(f"{EDGAR_BASE}/submissions/CIK{cik}.json")
        if not isinstance(result, dict):
            raise DataSourceError(source="EDGAR", message="unexpected payload (not a dict)")
        return result

    async def fetch_recent_filings(
        self, ticker: str, form_type: str, n: int = 4
    ) -> list[dict[str, str]]:
        sub = await self.fetch_submissions(ticker)
        cik = f"{int(sub.get('cik', 0)):010d}"
        recent = sub.get("filings", {}).get("recent", {})
        forms: list[str] = recent.get("form", [])
        accs: list[str] = recent.get("accessionNumber", [])
        filed: list[str] = recent.get("filingDate", [])
        periods: list[str] = recent.get("reportDate", [])
        primaries: list[str] = recent.get("primaryDocument", [])
        out: list[dict[str, str]] = []
        for i, form in enumerate(forms):
            if form != form_type:
                continue
            acc_no_dash = accs[i].replace("-", "")
            primary = primaries[i] if i < len(primaries) else ""
            primary_url = (
                f"{EDGAR_WWW}/Archives/edgar/data/{int(cik)}/{acc_no_dash}/{primary}"
            )
            out.append(
                {
                    "accession_number": accs[i],
                    "form_type": form,
                    "filed_date": filed[i] if i < len(filed) else "",
                    "period_of_report": periods[i] if i < len(periods) else "",
                    "primary_document": primary,
                    "primary_doc_url": primary_url,
                }
            )
            if len(out) >= n:
                break
        return out
