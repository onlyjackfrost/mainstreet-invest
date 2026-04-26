"""Tests for the ``get_sec_filing`` tool (EDGAR-backed)."""

from __future__ import annotations

import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.schemas import SecFilings
from mcp_servers.us_market.tools import get_sec_filing


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_recent_10ks_for_aapl() -> None:
    res = await get_sec_filing(ticker="AAPL", form_type="10-K", n=2)
    assert isinstance(res, SecFilings)
    assert res.ticker == "AAPL"
    assert res.form_type == "10-K"
    assert len(res.filings) <= 2
    assert all(f.accession_number for f in res.filings)


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_sec_filing_unknown_ticker_raises() -> None:
    with pytest.raises(NotFoundError):
        await get_sec_filing(ticker="ZZZZQQQQ", form_type="10-K", n=1)
