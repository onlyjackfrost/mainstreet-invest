"""Pydantic I/O types for tw_market tools."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

StatementType = Literal["income", "balance", "cashflow"]


class CompanyProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name_zh: str
    name_en: str | None
    industry: str
    listing_date: str | None
    website: str | None


class MonthlyRevenuePoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    month: int
    revenue_twd: int
    yoy_pct: float | None
    mom_pct: float | None


class MonthlyRevenue(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    points: list[MonthlyRevenuePoint]


class FinancialPeriodData(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    quarter: int
    line_items: dict[str, int]  # zh-TW key -> TWD


class FinancialStatements(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    statement_type: StatementType
    periods: list[FinancialPeriodData]


class DividendEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    cash_dividend_per_share: float | None
    stock_dividend_per_share: float | None
    ex_dividend_date: str | None


class DividendHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    events: list[DividendEvent]


class PriceBar(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    open: float
    high: float
    low: float
    close: float
    volume: int


class PriceHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: str
    bars: list[PriceBar]


class EtfHolding(BaseModel):
    model_config = ConfigDict(frozen=True)

    holding_ticker: str
    name: str
    weight_pct: float


class EtfHoldings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    as_of: str | None
    holdings: list[EtfHolding]


class Announcement(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    time: str | None
    subject: str
    url: str | None


class Announcements(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    since: str
    items: list[Announcement]


class EarningsCallMaterial(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    title: str
    pdf_url: str | None
    quarter: int | None


class EarningsCallMaterials(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    year: int
    materials: list[EarningsCallMaterial]


class ScreenerHit(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name: str
    industry: str | None
    latest_yoy_pct: float | None
    latest_revenue_twd: int | None


class ScreenerResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    filters_applied: dict[str, float | str | int]
    hits: list[ScreenerHit]
