"""Tests for the ``get_financial_statements`` MCP tool wrapper."""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import FinancialStatements
from mcp_servers.tw_market.tools import get_financial_statements


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_financials_income_statement() -> None:
    stmt = await get_financial_statements(ticker="2330.TW", statement_type="income", n=4)
    assert isinstance(stmt, FinancialStatements)
    assert stmt.statement_type == "income"
    assert len(stmt.periods) >= 1
    period = stmt.periods[0]
    assert period.year >= 2020
    assert period.line_items
