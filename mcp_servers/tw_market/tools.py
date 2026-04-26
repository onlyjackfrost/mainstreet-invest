"""MCP tool implementations for tw_market."""

from __future__ import annotations

from .schemas import (
    CompanyProfile,
    FinancialPeriodData,
    FinancialStatements,
    MonthlyRevenue,
    MonthlyRevenuePoint,
    StatementType,
)
from .twse_client import TwseClient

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
