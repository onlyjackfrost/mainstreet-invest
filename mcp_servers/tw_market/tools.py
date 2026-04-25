"""MCP tool implementations for tw_market."""

from __future__ import annotations

from .schemas import CompanyProfile, MonthlyRevenue, MonthlyRevenuePoint
from .twse_client import TwseClient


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


def _pct(raw: object) -> float | None:
    if raw in (None, "", "-"):
        return None
    try:
        return float(str(raw).replace(",", ""))
    except (ValueError, TypeError):
        return None
