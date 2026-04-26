"""MCP tool implementations for tw_market."""

from __future__ import annotations

from typing import Any

from .mops_client import MopsClient
from .schemas import (
    Announcement,
    Announcements,
    CompanyProfile,
    DividendEvent,
    DividendHistory,
    EarningsCallMaterial,
    EarningsCallMaterials,
    EtfHolding,
    EtfHoldings,
    FinancialPeriodData,
    FinancialStatements,
    MonthlyRevenue,
    MonthlyRevenuePoint,
    PriceBar,
    PriceHistory,
    ScreenerHit,
    ScreenerResult,
    StatementType,
)
from .twse_client import TwseClient
from .yfinance_client import fetch_etf_holdings as _yf_etf_holdings
from .yfinance_client import fetch_price_history as _yf_history

_CASH_DIVIDEND_FIELDS: tuple[str, ...] = (
    "股東配發-盈餘分配之現金股利(元/股)",
    "股東配發-法定盈餘公積發放之現金(元/股)",
    "股東配發-資本公積發放之現金(元/股)",
)
_STOCK_DIVIDEND_FIELDS: tuple[str, ...] = (
    "股東配發-盈餘轉增資配股(元/股)",
    "股東配發-法定盈餘公積轉增資配股(元/股)",
    "股東配發-資本公積轉增資配股(元/股)",
)

_FIN_META_KEYS: frozenset[str] = frozenset(
    {"出表日期", "公司代號", "公司名稱", "年度", "季別"}
)


async def get_company_profile(ticker: str) -> CompanyProfile:
    """Fetch company profile (name, industry, listing date) for a TW listed company.

    Args:
        ticker: 4-digit TW ticker, optionally with ``.TW``/``.TWO`` suffix
            (e.g. ``"2330"`` or ``"2330.TW"``).
    """
    async with TwseClient() as client:
        row = await client.fetch_company_profile(ticker)
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return CompanyProfile(
        ticker=canonical.upper(),
        name_zh=str(row.get("公司名稱", "")),
        name_en=(str(row["英文簡稱"]) if row.get("英文簡稱") else None),
        industry=str(row.get("產業別", "")),
        listing_date=(str(row["上市日期"]) if row.get("上市日期") else None),
        website=(str(row["公司網址"]) if row.get("公司網址") else None),
    )


async def get_monthly_revenue(ticker: str, n: int = 24) -> MonthlyRevenue:
    """Fetch up to n recent monthly revenues for a TW listed company.

    Each point includes raw revenue (TWD), YoY %, and MoM %.

    Note: TWSE ``opendata/t187ap05_L`` only exposes the latest reporting month
    per company, so ``points`` typically contains a single entry. ``n`` caps
    the slice for forward-compatibility if upstream ever returns history.
    """
    async with TwseClient() as client:
        rows = await client.fetch_monthly_revenue(ticker, n=n)
    points = [_to_point(r) for r in rows]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return MonthlyRevenue(ticker=canonical.upper(), points=points)


def _to_point(row: dict[str, object]) -> MonthlyRevenuePoint:
    # ``資料年月`` is ROC民國 format e.g. ``"11503"`` → 民國 115 年 3 月 → 2026-03.
    yyyymm = str(row["資料年月"])
    roc_year = int(yyyymm[:-2])
    month = int(yyyymm[-2:])
    return MonthlyRevenuePoint(
        year=roc_year + 1911,
        month=month,
        revenue_twd=int(str(row["營業收入-當月營收"]).replace(",", "")),
        yoy_pct=_pct(row.get("營業收入-去年同月增減(%)")),
        mom_pct=_pct(row.get("營業收入-上月比較增減(%)")),
    )


async def get_financial_statements(
    ticker: str, statement_type: StatementType, n: int = 8
) -> FinancialStatements:
    """Fetch quarterly financial statements (income / balance / cashflow) for a TW company.

    Note: TWSE OpenAPI only exposes a single (latest) period per company per
    dataset, so ``periods`` typically contains one entry. ``n`` caps the slice
    for forward-compatibility. ``statement_type='cashflow'`` is not currently
    supported (TWSE OpenAPI does not expose it).

    Args:
        ticker: TW ticker.
        statement_type: ``'income'`` | ``'balance'`` | ``'cashflow'``.
        n: most recent N periods to return.
    """
    async with TwseClient() as client:
        rows = await client.fetch_financial_statements(ticker, statement_type, n=n)
    periods = [_to_period(r) for r in rows]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return FinancialStatements(
        ticker=canonical.upper(), statement_type=statement_type, periods=periods
    )


def _to_period(row: dict[str, object]) -> FinancialPeriodData:
    # ``年度`` is ROC民國 (e.g. "114" → 2025). ``季別`` is "1".."4".
    roc_year = int(str(row["年度"]))
    quarter_raw = row.get("季別")
    quarter = int(str(quarter_raw)) if quarter_raw not in (None, "") else 4
    line_items: dict[str, int] = {}
    for k, v in row.items():
        if k in _FIN_META_KEYS:
            continue
        # Skip per-share / ratio fields that are denominated in NTD-per-share
        # (e.g. EPS, book value per share) -- line_items are whole-company
        # TWD totals only.
        if "每股" in k:
            continue
        parsed = _parse_amount(v)
        if parsed is not None:
            line_items[k] = parsed
    return FinancialPeriodData(
        year=roc_year + 1911, quarter=quarter, line_items=line_items
    )


def _parse_amount(raw: object) -> int | None:
    """Parse a TWSE numeric string (decimal or comma-grouped) to int TWD.

    Returns ``None`` for blanks, dashes, or non-numeric strings (e.g. ratios
    that we don't want as line items). Decimals are truncated toward zero.
    """
    if raw in (None, "", "-"):
        return None
    s = str(raw).replace(",", "").strip()
    if not s:
        return None
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


def _pct(raw: object) -> float | None:
    if raw in (None, "", "-"):
        return None
    try:
        return float(str(raw).replace(",", ""))
    except (ValueError, TypeError):
        return None


async def get_dividend_history(ticker: str, years: int = 10) -> DividendHistory:
    """Fetch up to N years of dividend history (cash + stock) for a TW company.

    Note: TWSE ``opendata/t187ap45_L`` only exposes the latest dividend
    resolution per company, so ``events`` typically contains a single entry.
    ``years`` caps the slice for forward-compatibility.

    The TWSE dataset splits cash/stock dividends across three sub-fields each
    (earnings, legal-reserve, capital-surplus); we sum them into a single
    per-share value. ``ex_dividend_date`` falls back to the board-resolution
    distribution date because TWSE does not expose a true ex-date in this feed.
    """
    async with TwseClient() as client:
        rows = await client.fetch_dividend_history(ticker, years=years)
    events = [_to_dividend_event(r) for r in rows]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return DividendHistory(ticker=canonical.upper(), events=events)


def _to_dividend_event(row: dict[str, object]) -> DividendEvent:
    # ``股利年度`` is ROC民國 (e.g. "114" → 2025)
    roc_year_raw = row.get("股利年度") or row.get("股利所屬年度") or row.get("年度")
    roc_year = int(str(roc_year_raw)) if roc_year_raw not in (None, "") else 0
    year = roc_year + 1911 if roc_year else 0
    cash = _sum_per_share(row, _CASH_DIVIDEND_FIELDS)
    stock = _sum_per_share(row, _STOCK_DIVIDEND_FIELDS)
    # TWSE feed has no true ex-dividend date; use board-resolution distribution
    # date if present (ROC民國 yyyymmdd, e.g. "1150210" → 2026-02-10).
    ex_date = _roc_date_to_iso(row.get("董事會（擬議）股利分派日"))  # noqa: RUF001
    return DividendEvent(
        year=year,
        cash_dividend_per_share=cash,
        stock_dividend_per_share=stock,
        ex_dividend_date=ex_date,
    )


def _sum_per_share(row: dict[str, object], fields: tuple[str, ...]) -> float | None:
    parts = [_float_or_none(row.get(f)) for f in fields]
    present = [p for p in parts if p is not None]
    if not present:
        return None
    return sum(present)


def _float_or_none(raw: object) -> float | None:
    if raw in (None, "", "-"):
        return None
    try:
        return float(str(raw).replace(",", ""))
    except (ValueError, TypeError):
        return None


def _roc_date_to_iso(raw: object) -> str | None:
    if raw in (None, "", "-"):
        return None
    s = str(raw).strip()
    # ROC民國 yyyymmdd: 7 digits where first 3 are ROC year
    if len(s) != 7 or not s.isdigit():
        return None
    roc_year = int(s[:3])
    month = int(s[3:5])
    day = int(s[5:7])
    return f"{roc_year + 1911:04d}-{month:02d}-{day:02d}"


async def get_price_history(ticker: str, period: str = "3mo") -> PriceHistory:
    """Fetch OHLCV daily bars for a TW ticker via yfinance (Yahoo Finance).

    Args:
        ticker: TW ticker, optionally with ``.TW``/``.TWO`` suffix
            (e.g. ``"2330"`` or ``"2330.TW"``). Bare 4-digit tickers are
            normalised to ``.TW`` for the Yahoo lookup.
        period: yfinance period string (``"1mo"``, ``"3mo"``, ``"6mo"``,
            ``"1y"``, ``"2y"``, ``"5y"``, ``"10y"``, ``"ytd"``, ``"max"``).
    """
    yahoo_symbol = ticker if "." in ticker else f"{ticker}.TW"
    bars_raw = await _yf_history(yahoo_symbol, period=period)
    bars = [PriceBar(**b) for b in bars_raw]
    return PriceHistory(ticker=yahoo_symbol.upper(), period=period, bars=bars)


async def get_etf_holdings(ticker: str) -> EtfHoldings:
    """Fetch the top holdings of a TW-listed ETF (e.g. ``0050``, ``006208``).

    Note: TWSE OpenAPI does not expose ETF constituent holdings (only fund
    metadata, in ``opendata/t187ap47_L``). We therefore source holdings from
    Yahoo Finance via ``yfinance.Ticker.funds_data.top_holdings``. Yahoo only
    surfaces the top ~10 positions per ETF, not the full constituent list -
    callers needing exhaustive coverage should consult the issuer directly
    (e.g. yuantaetfs.com for 0050).

    Args:
        ticker: TW ticker, optionally with ``.TW`` / ``.TWO`` suffix
            (e.g. ``"0050"`` or ``"0050.TW"``).
    """
    yahoo_symbol = ticker if "." in ticker else f"{ticker}.TW"
    rows = await _yf_etf_holdings(yahoo_symbol)
    holdings = [
        EtfHolding(
            holding_ticker=str(r.get("holding_ticker", "")).strip(),
            name=str(r.get("name", "")).strip(),
            weight_pct=_float_or_none(r.get("weight_pct")) or 0.0,
        )
        for r in rows
    ]
    holdings = sorted(holdings, key=lambda h: h.weight_pct, reverse=True)
    return EtfHoldings(ticker=yahoo_symbol.upper(), as_of=None, holdings=holdings)


async def get_material_announcements(ticker: str, since: str) -> Announcements:
    """Fetch MOPS material announcements (重大訊息) for a TW company since ``since``.

    Sourced from ``mops.twse.com.tw/mops/api/t05st01`` (the JSON backend of the
    "歷史重大訊息" SPA page). Items are sorted most-recent first and filtered
    to ``date >= since``. Each item carries an ISO ``date``, optional ``time``,
    ``subject`` (zh-TW), and a deep-link ``url`` into the MOPS detail page.

    Args:
        ticker: TW ticker, optionally with ``.TW``/``.TWO`` suffix
            (e.g. ``"2330"`` or ``"2330.TW"``).
        since: ISO date ``YYYY-MM-DD`` lower bound (inclusive).
    """
    async with MopsClient() as client:
        rows = await client.fetch_material_announcements(
            ticker, since_yyyy_mm_dd=since
        )
    items = [
        Announcement(
            date=r["date"],
            time=r.get("time") or None,
            subject=r["subject"],
            url=r.get("url") or None,
        )
        for r in rows
        if r.get("date") and r["date"] >= since
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return Announcements(ticker=canonical.upper(), since=since, items=items)


async def get_earnings_call_materials(
    ticker: str, year: int
) -> EarningsCallMaterials:
    """Fetch MOPS earnings-call (法人說明會) materials for a TW company in a given year.

    Sourced from MOPS' ``ajax_t100sb02_1`` legacy report ("法人說明會一覽表"),
    proxied via the modern SPA's ``/mops/api/redirectToOld`` gateway. Each
    material carries an ISO ``date``, the meeting summary as ``title``, an
    optional ``pdf_url`` (Chinese presentation, GET-able legacy
    ``FileDownLoad`` URL), and an inferred ``quarter`` (1..4 if mentioned in
    the title text — many investor meetings are quarterly results events).

    Args:
        ticker: TW ticker, optionally with ``.TW``/``.TWO`` suffix
            (e.g. ``"2330"`` or ``"2330.TW"``).
        year: AD year (e.g. ``2025``); converted to ROC民國 internally.
    """
    async with MopsClient() as client:
        rows = await client.fetch_earnings_call_materials(ticker, year=year)
    materials: list[EarningsCallMaterial] = []
    for r in rows:
        date_v = r.get("date")
        title_v = r.get("title")
        if not isinstance(date_v, str) or not isinstance(title_v, str):
            continue
        pdf_v = r.get("pdf_url")
        quarter_v = r.get("quarter")
        materials.append(
            EarningsCallMaterial(
                date=date_v,
                title=title_v,
                pdf_url=pdf_v if isinstance(pdf_v, str) else None,
                quarter=quarter_v if isinstance(quarter_v, int) else None,
            )
        )
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return EarningsCallMaterials(
        ticker=canonical.upper(), year=year, materials=materials
    )


async def screen_by_fundamentals(
    min_latest_monthly_yoy_pct: float | None = None,
    industry_contains: str | None = None,
    limit: int = 50,
) -> ScreenerResult:
    """Screen TW listed companies by fundamental filters using cached TWSE data.

    Args:
        min_latest_monthly_yoy_pct: keep only companies whose latest monthly
            revenue YoY >= this %.
        industry_contains: substring match (case-insensitive) on the industry field.
        limit: cap on number of hits returned.
    """
    async with TwseClient() as client:
        companies, revenues = await client.fetch_screener_universe()
    latest_rev: dict[str, dict[str, Any]] = {}
    for r in revenues:
        code = r.get("公司代號")
        if not code:
            continue
        if code not in latest_rev:
            latest_rev[code] = r
    hits: list[ScreenerHit] = []
    for c in companies:
        code = c.get("公司代號")
        if not code:
            continue
        rev = latest_rev.get(code)
        # Use the same field-name fallbacks from get_monthly_revenue
        yoy = (
            _pct(
                rev.get("營業收入-去年同月增減(%)") or rev.get("去年同月增減(%)")
            )
            if rev
            else None
        )
        rev_field = (
            (rev.get("營業收入-當月營收") or rev.get("當月營收")) if rev else None
        )
        revenue: int | None = None
        if rev_field:
            try:
                revenue = int(float(str(rev_field).replace(",", "")))
            except (ValueError, TypeError):
                revenue = None
        if min_latest_monthly_yoy_pct is not None and (
            yoy is None or yoy < min_latest_monthly_yoy_pct
        ):
            continue
        industry = c.get("產業別") or ""
        if industry_contains and industry_contains.lower() not in industry.lower():
            continue
        hits.append(
            ScreenerHit(
                ticker=f"{code}.TW",
                name=c.get("公司名稱", ""),
                industry=industry or None,
                latest_yoy_pct=yoy,
                latest_revenue_twd=revenue,
            )
        )
    hits.sort(key=lambda h: (h.latest_yoy_pct or -9999), reverse=True)
    filters: dict[str, float | str | int] = {"limit": limit}
    if min_latest_monthly_yoy_pct is not None:
        filters["min_latest_monthly_yoy_pct"] = min_latest_monthly_yoy_pct
    if industry_contains:
        filters["industry_contains"] = industry_contains
    return ScreenerResult(filters_applied=filters, hits=hits[:limit])
