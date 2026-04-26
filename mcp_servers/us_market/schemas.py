"""Pydantic types for us_market tools."""
from __future__ import annotations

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
