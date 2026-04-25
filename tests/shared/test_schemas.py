import pytest
from datetime import date
from decimal import Decimal
from pydantic import ValidationError

from mcp_servers.shared.schemas import (
    Ticker,
    Money,
    Currency,
    FinancialPeriod,
    Market,
)


class TestTicker:
    def test_tw_ticker_normalizes_to_uppercase_with_suffix(self):
        t = Ticker(symbol="2330.tw")
        assert t.symbol == "2330.TW"
        assert t.market == Market.TW

    def test_us_ticker_no_suffix(self):
        t = Ticker(symbol="aapl")
        assert t.symbol == "AAPL"
        assert t.market == Market.US

    def test_dot_b_us_ticker_supported(self):
        t = Ticker(symbol="BRK.B")
        assert t.symbol == "BRK.B"
        assert t.market == Market.US

    def test_invalid_ticker_rejected(self):
        with pytest.raises(ValidationError):
            Ticker(symbol="")


class TestMoney:
    def test_money_with_currency(self):
        m = Money(amount=Decimal("142.50"), currency=Currency.TWD)
        assert m.amount == Decimal("142.50")
        assert m.currency == Currency.TWD

    def test_money_serializes_amount_as_string(self):
        m = Money(amount=Decimal("142.50"), currency=Currency.USD)
        dumped = m.model_dump(mode="json")
        assert dumped["amount"] == "142.50"


class TestFinancialPeriod:
    def test_quarterly_period(self):
        p = FinancialPeriod(year=2025, quarter=3)
        assert str(p) == "2025Q3"

    def test_annual_period(self):
        p = FinancialPeriod(year=2025, quarter=None)
        assert str(p) == "2025"

    def test_invalid_quarter_rejected(self):
        with pytest.raises(ValidationError):
            FinancialPeriod(year=2025, quarter=5)
