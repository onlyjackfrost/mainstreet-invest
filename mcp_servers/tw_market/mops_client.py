"""MOPS (公開資訊觀測站) JSON API client.

The legacy MOPS HTML form endpoints (``/mops/web/ajax_t05st01``) are firewalled
to browsers (returning a "FOR SECURITY REASONS, THIS PAGE CAN NOT BE ACCESSED"
page on direct POST). The site has been redesigned (~2024) as a Vue SPA at
``https://mops.twse.com.tw/mops/`` that talks to a public, header-light JSON
API rooted at ``https://mops.twse.com.tw/mops/api/``.

For the "歷史重大訊息" (historical material announcements) page (``t05st01``),
the SPA POSTs the parameters object directly (no ``apiName``/``parameters``
envelope, ``s=="base"`` branch in the SPA bundle) to::

    POST https://mops.twse.com.tw/mops/api/t05st01
    Content-Type: application/json

    {"companyId": "2330",
     "year":      "113",
     "month":     "all",
     "firstDay":  "all",
     "lastDay":   "all"}

``year`` is ROC民國 (西元 - 1911). The response shape is::

    {"code": 200,
     "message": "查詢成功",
     "result": {
        "marketName": "上市公司",
        "companyId": "2330",
        "companyAbbreviation": "台積電",
        "tradingUrl":   "...",
        "financialUrl": "...",
        "titles": [{"main": "公司代號"}, {"main": "公司名稱"},
                   {"main": "發言日期"}, {"main": "發言時間"},
                   {"main": "主旨"},     {"main": "詳細資料"}],
        "data":   [["2330", "台積電", "113/01/03", "16:08:07",
                    "公告本公司...",
                    {"apiName":   "t05st01_detail",
                     "parameters": {"companyId":"2330",
                                    "marketKind":"sii",
                                    "enterDate":"1130103",
                                    "serialNumber":"1"}}], ...]}}

We loop the ROC years that overlap ``since..today`` and concatenate ``data``
rows. Detail pages are constructed deterministically from the per-row
parameters (the SPA builds them client-side too).
"""

from __future__ import annotations

import re
from contextlib import AsyncExitStack
from datetime import date, datetime
from typing import Any
from urllib.parse import urlencode

import httpx

from mcp_servers.shared.errors import DataSourceError, RateLimitError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.logging import get_logger
from mcp_servers.shared.ratelimit import TokenBucket

log = get_logger("tw_market")

MOPS_API_BASE = "https://mops.twse.com.tw/mops/api"
# Detail-page deep-link: the SPA renders these URLs from the per-row params.
MOPS_DETAIL_BASE = "https://mops.twse.com.tw/mops/#/web/t05st01_detail"
# Legacy MOPS server (mopsov) hosts the file-download endpoint and the redirect
# targets returned by the modern ``redirectToOld`` API. PDFs are served via
# this endpoint as GET-able resources.
MOPS_LEGACY_BASE = "https://mopsov.twse.com.tw"
MOPS_FILE_DOWNLOAD = f"{MOPS_LEGACY_BASE}/server-java/FileDownLoad"
# Markets to probe when caller does not specify TYPEK. ``sii`` (上市/listed)
# covers most large-caps; ``otc`` (上櫃/OTC) covers the rest. ``rotc`` and
# ``pub`` are rarer and skipped by default.
_DEFAULT_MARKETS: tuple[str, ...] = ("sii", "otc")
# Match a ROC-style date like ``114/01/16`` (single-day) or
# ``114/02/17 至 114/02/18`` (range — we keep the start date).
_ROC_SLASH_DATE_RE = re.compile(r"(\d{2,3}/\d{1,2}/\d{1,2})")
# Find PDF filenames embedded in the legacy onclick handler, e.g.
# ``fileName.value="233020250116M001.pdf"``.
_PDF_NAME_RE = re.compile(r'fileName\.value="([^"]+\.pdf)"', re.IGNORECASE)
# Crude quarter inference from the "擇要訊息" (summary) column, e.g.
# "公布本公司2024年第4季財務報告" -> 4.
_QUARTER_RE = re.compile(r"第\s*([1-4])\s*季")


class MopsClient:
    """Async client for the MOPS JSON API (no auth, header-light)."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        # MOPS is friendly but not a CDN - keep modest pace.
        self._bucket = TokenBucket(rate_per_second=2.0, capacity=2)

    async def __aenter__(self) -> MopsClient:
        self._client = await self._stack.enter_async_context(
            build_client(scope="tw_market_mops")
        )
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    @staticmethod
    def _bare(ticker: str) -> str:
        return ticker.upper().replace(".TW", "").replace(".TWO", "")

    @staticmethod
    def _iso_to_date(iso: str) -> date:
        return datetime.strptime(iso, "%Y-%m-%d").date()

    @staticmethod
    def _roc_slash_to_iso(roc: str) -> str | None:
        """Convert MOPS ROC date ``"113/01/03"`` to ISO ``"2024-01-03"``.

        Returns None on malformed input rather than raising; MOPS occasionally
        returns ``"-"`` placeholders.
        """
        s = roc.strip()
        parts = s.split("/")
        if len(parts) != 3:
            return None
        try:
            roc_year = int(parts[0])
            month = int(parts[1])
            day = int(parts[2])
        except ValueError:
            return None
        return f"{roc_year + 1911:04d}-{month:02d}-{day:02d}"

    async def _post_t05st01(self, company_id: str, roc_year: int) -> list[list[Any]]:
        """POST one ROC-year query and return the ``result.data`` rows.

        Returns ``[]`` for "no data this year" (MOPS returns ``code=200`` with
        an empty result, or ``code=500`` "傳入參數異常" for years pre-listing -
        we treat both as empty rather than fatal).
        """
        assert self._client is not None, "use MopsClient as async context manager"
        await self._bucket.acquire()
        url = f"{MOPS_API_BASE}/t05st01"
        body: dict[str, str] = {
            "companyId": company_id,
            "year": str(roc_year),
            "month": "all",
            "firstDay": "all",
            "lastDay": "all",
        }
        try:
            r = await self._client.post(url, json=body)
        except httpx.HTTPError as e:
            raise DataSourceError(source="MOPS", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="MOPS")
        if r.status_code != 200:
            raise DataSourceError(source="MOPS", message=f"HTTP {r.status_code}")
        try:
            payload = r.json()
        except ValueError as e:
            raise DataSourceError(source="MOPS", message=f"non-JSON body: {e}") from e
        if not isinstance(payload, dict):
            raise DataSourceError(source="MOPS", message="unexpected payload shape")
        # Empty / parameter-rejected years are common (e.g. before listing) -
        # treat as no-data rather than fatal so the date-window loop is robust.
        if payload.get("code") != 200:
            return []
        result = payload.get("result")
        if not isinstance(result, dict):
            return []
        data = result.get("data")
        if not isinstance(data, list):
            return []
        # Each row is itself a list per the ``titles`` schema.
        return [row for row in data if isinstance(row, list)]

    async def fetch_material_announcements(
        self, ticker: str, since_yyyy_mm_dd: str
    ) -> list[dict[str, str]]:
        """Fetch material announcements (重大訊息) since ``since_yyyy_mm_dd``.

        Iterates the ROC years that overlap ``[since, today]`` (typically 1-2
        queries for a 180-day window) and merges results. Returns dicts with
        ISO ``date``, optional ``time``, ``subject``, and ``url`` (deep-link
        to the MOPS detail page). Rows older than ``since`` are filtered out.
        """
        bare = self._bare(ticker)
        try:
            since_d = self._iso_to_date(since_yyyy_mm_dd)
        except ValueError as e:
            raise DataSourceError(
                source="MOPS", message=f"invalid since= '{since_yyyy_mm_dd}': {e}"
            ) from e
        today = date.today()
        # ROC year = AD year - 1911. Inclusive range so a since=YYYY-12-30
        # query that crosses into the next ROC year still hits both.
        roc_years = list(range(since_d.year - 1911, today.year - 1911 + 1))

        out: list[dict[str, str]] = []
        for roc_year in roc_years:
            rows = await self._post_t05st01(bare, roc_year)
            for row in rows:
                # row layout per ``titles``:
                # [companyId, companyName, ROC date, time, subject, detail-action]
                if len(row) < 5:
                    continue
                roc_date = str(row[2]) if row[2] is not None else ""
                iso_date = self._roc_slash_to_iso(roc_date)
                if iso_date is None or iso_date < since_yyyy_mm_dd:
                    continue
                time_s = str(row[3]) if row[3] not in (None, "") else None
                subject = str(row[4]) if row[4] is not None else ""
                detail_url = self._detail_url(row[5]) if len(row) > 5 else None
                out.append(
                    {
                        "date": iso_date,
                        "time": time_s or "",
                        "subject": subject,
                        "url": detail_url or "",
                    }
                )
        # Most-recent first - MOPS returns oldest-first within a year, and we
        # iterate years ascending, so reverse for caller convenience.
        out.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
        return out

    async def _redirect_to_old(
        self, api_name: str, parameters: dict[str, str | int]
    ) -> str | None:
        """Resolve a legacy MOPS report URL via the modern SPA's gateway.

        The 2024 SPA proxies legacy reports (where the legacy backend cannot
        be hit directly because of an IP/Referer firewall) through
        ``POST /mops/api/redirectToOld`` with body
        ``{"apiName": <name>, "parameters": <flat-dict>}``. The reply is
        ``{"code": 200, "result": {"url": "https://mopsov.twse.com.tw/..."}}``
        — that target URL is itself fetchable (no auth) and serves the
        legacy HTML.

        Returns ``None`` for ``code != 200`` (treated as "no data").
        """
        assert self._client is not None, "use MopsClient as async context manager"
        await self._bucket.acquire()
        url = f"{MOPS_API_BASE}/redirectToOld"
        body = {"apiName": api_name, "parameters": parameters}
        try:
            r = await self._client.post(url, json=body)
        except httpx.HTTPError as e:
            raise DataSourceError(source="MOPS", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="MOPS")
        if r.status_code != 200:
            raise DataSourceError(source="MOPS", message=f"HTTP {r.status_code}")
        try:
            payload = r.json()
        except ValueError as e:
            raise DataSourceError(source="MOPS", message=f"non-JSON body: {e}") from e
        if not isinstance(payload, dict) or payload.get("code") != 200:
            return None
        result = payload.get("result")
        if not isinstance(result, dict):
            return None
        target = result.get("url")
        return target if isinstance(target, str) else None

    async def _fetch_legacy_html(self, url: str) -> str:
        """Fetch a legacy MOPS report URL (HTML body) returned by ``redirectToOld``."""
        assert self._client is not None, "use MopsClient as async context manager"
        await self._bucket.acquire()
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise DataSourceError(source="MOPS", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="MOPS")
        if r.status_code != 200:
            raise DataSourceError(source="MOPS", message=f"HTTP {r.status_code}")
        return r.text

    async def fetch_earnings_call_materials(
        self, ticker: str, year: int
    ) -> list[dict[str, str | int | None]]:
        """法人說明會一覽表 — investor / earnings-call presentations.

        Sourced from MOPS' ``ajax_t100sb02_1`` legacy report (proxied via
        ``/mops/api/redirectToOld``). The report lists, for a given公告年度
        (公司代號 optional, market TYPEK required), each scheduled investor
        meeting with: 召開日期 (ROC date), 時間, 地點, 擇要訊息 (summary),
        中文/英文簡報 PDF filenames, 公司網站, 影音連結, 其他事項.

        We probe markets ``sii`` (上市) and ``otc`` (上櫃) and merge results;
        callers can pass either ``"2330"`` or ``"2330.TW"``. For each row we
        emit a flat dict with: ``date`` (ISO), ``title`` (the 擇要訊息
        summary), ``pdf_url`` (GET-able legacy ``FileDownLoad`` URL for the
        Chinese PDF, or ``None`` if absent), and ``quarter`` (1..4 inferred
        from the title text, or ``None``).
        """
        bare = self._bare(ticker)
        roc_year = year - 1911
        if roc_year < 1:
            return []
        out: list[dict[str, str | int | None]] = []
        for market in _DEFAULT_MARKETS:
            params: dict[str, str | int] = {
                "TYPEK": market,
                "year": str(roc_year),
                "month": "",
                "co_id": bare,
                "encodeURIComponent": 1,
                "step": 1,
                "firstin": 1,
                "off": 1,
            }
            target = await self._redirect_to_old("ajax_t100sb02_1", params)
            if target is None:
                continue
            html = await self._fetch_legacy_html(target)
            rows = self._parse_t100sb02_1(html)
            if rows:
                out.extend(rows)
                # If we found rows in one market, the company belongs to it -
                # no need to probe the others (a 4-digit ticker is unique).
                break
        # Most-recent first.
        out.sort(key=lambda r: str(r.get("date") or ""), reverse=True)
        return out

    @staticmethod
    def _parse_t100sb02_1(html: str) -> list[dict[str, str | int | None]]:
        """Parse rows from the legacy ``ajax_t100sb02_1`` HTML table.

        We avoid pulling in a full HTML parser dependency for one report;
        the table shape is stable and tightly delimited by
        ``<tr class='even|odd' data-type='body'>...</tr>`` blocks, each
        containing exactly the columns: 公司代號, 公司名稱, 召開日期,
        時間, 地點, 擇要訊息, 中文檔案, 英文檔案, 網站, 影音, 其他, 歷年.
        """
        row_re = re.compile(
            r"<tr\s+class='(?:even|odd)'\s+data-type='body'[^>]*>(.*?)</tr>",
            re.DOTALL | re.IGNORECASE,
        )
        cell_re = re.compile(r"<td\b[^>]*>(.*?)</td>", re.DOTALL | re.IGNORECASE)
        out: list[dict[str, str | int | None]] = []
        for row_html in row_re.findall(html):
            cells = cell_re.findall(row_html)
            if len(cells) < 7:
                continue
            roc_date_cell = MopsClient._strip_tags(cells[2])
            iso_date = MopsClient._roc_slash_to_iso_loose(roc_date_cell)
            if iso_date is None:
                continue
            title = MopsClient._strip_tags(cells[5]).strip()
            pdf_cell = cells[6]
            pdf_match = _PDF_NAME_RE.search(pdf_cell)
            pdf_url: str | None = None
            if pdf_match:
                fname = pdf_match.group(1)
                pdf_url = (
                    f"{MOPS_FILE_DOWNLOAD}?step=9"
                    f"&filePath=/home/html/nas/STR/"
                    f"&fileName={fname}"
                    f"&functionName=t100sb02_1"
                )
            qmatch = _QUARTER_RE.search(title)
            quarter: int | None = int(qmatch.group(1)) if qmatch else None
            out.append(
                {
                    "date": iso_date,
                    "title": title,
                    "pdf_url": pdf_url,
                    "quarter": quarter,
                }
            )
        return out

    @staticmethod
    def _strip_tags(html_fragment: str) -> str:
        """Cheap tag stripper for short HTML fragments inside a single ``<td>``.

        Collapses runs of whitespace; preserves text content. Not suitable
        for general HTML, but the legacy MOPS table cells are well-formed
        and never contain malicious markup.
        """
        text = re.sub(r"<[^>]+>", " ", html_fragment)
        text = text.replace("&nbsp;", " ").replace("&amp;", "&")
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _roc_slash_to_iso_loose(cell_text: str) -> str | None:
        """Convert a ROC date cell to ISO, taking the first date if a range.

        Example inputs: ``"114/01/16"`` or ``"114/02/17 至 114/02/18"``.
        Returns ``None`` for anything we can't parse.
        """
        m = _ROC_SLASH_DATE_RE.search(cell_text)
        if m is None:
            return None
        return MopsClient._roc_slash_to_iso(m.group(1))

    @staticmethod
    def _detail_url(action: object) -> str | None:
        """Build a deep-link to the MOPS detail page from the per-row action.

        The SPA itself does this client-side; we mirror the URL shape so the
        MCP caller can navigate directly. Returns None if the action payload
        is missing or malformed.
        """
        if not isinstance(action, dict):
            return None
        params = action.get("parameters")
        if not isinstance(params, dict):
            return None
        # Stringify safe scalars only - the SPA's parameters are flat strings.
        flat: dict[str, str] = {
            k: str(v) for k, v in params.items() if isinstance(v, str | int)
        }
        if not flat:
            return None
        return f"{MOPS_DETAIL_BASE}?{urlencode(flat)}"
