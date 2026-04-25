"""Pydantic v2 base schemas shared across all MCP servers."""
from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Market(str, Enum):
    TW = "TW"
    US = "US"


class Currency(str, Enum):
    TWD = "TWD"
    USD = "USD"
    EUR = "EUR"
    JPY = "JPY"


class Ticker(BaseModel):
    """Normalized ticker symbol. TW symbols carry `.TW`/`.TWO` suffix."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1, max_length=20)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize(cls, v: str) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Ticker symbol must be a non-empty string")
        return v.strip().upper()

    @property
    def market(self) -> Market:
        return Market.TW if self.symbol.endswith((".TW", ".TWO")) else Market.US


class Money(BaseModel):
    model_config = ConfigDict(frozen=True)

    amount: Decimal
    currency: Currency

    def model_dump(self, **kwargs: Any) -> dict[str, Any]:
        # Force Decimal → str in JSON mode so floats don't lose precision.
        if kwargs.get("mode") == "json":
            data = super().model_dump(**kwargs)
            data["amount"] = str(self.amount)
            return data
        return super().model_dump(**kwargs)


class FinancialPeriod(BaseModel):
    """Annual (quarter=None) or quarterly fiscal period."""

    model_config = ConfigDict(frozen=True)

    year: int = Field(ge=1900, le=2100)
    quarter: int | None = Field(default=None, ge=1, le=4)

    def __str__(self) -> str:
        return f"{self.year}Q{self.quarter}" if self.quarter else str(self.year)
