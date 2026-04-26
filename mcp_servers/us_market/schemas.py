"""Pydantic types for us_market tools."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class UsCompanyProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name: str
    cik: str
    sector: str | None
    industry: str | None
    website: str | None
    summary: str | None


class UsFinancialPeriod(BaseModel):
    model_config = ConfigDict(frozen=True)

    period_end: str  # YYYY-MM-DD
    line_items: dict[str, float | None]


class UsFinancials(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: Literal["annual", "quarterly"]
    periods: list[UsFinancialPeriod]


class SecFiling(BaseModel):
    model_config = ConfigDict(frozen=True)

    accession_number: str
    form_type: str
    filed_date: str
    period_of_report: str | None
    primary_document: str
    primary_doc_url: str


class SecFilings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    form_type: str
    filings: list[SecFiling]


class UsPriceBar(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class UsPriceHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: str
    bars: list[UsPriceBar]


class UsEtfHolding(BaseModel):
    model_config = ConfigDict(frozen=True)

    holding_ticker: str
    name: str | None
    weight_pct: float


class UsEtfHoldings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    holdings: list[UsEtfHolding]


class InsiderTrade(BaseModel):
    model_config = ConfigDict(frozen=True)

    accession_number: str
    filed_date: str
    primary_doc_url: str
    insider_summary: str | None  # not always parseable from index


class InsiderTrades(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    trades: list[InsiderTrade]


class EarningsRelease(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    eps_estimate: float | None
    eps_reported: float | None
    surprise_pct: float | None


class EarningsReleases(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    releases: list[EarningsRelease]
