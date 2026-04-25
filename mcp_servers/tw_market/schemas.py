"""Pydantic I/O types for tw_market tools."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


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
