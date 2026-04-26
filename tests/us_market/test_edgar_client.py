"""Tests for the SEC EDGAR client.

These tests use VCR cassettes (via ``pytest-recording``) to record live SEC
EDGAR responses on first run and replay them on subsequent runs.
"""

from __future__ import annotations

import pytest

from mcp_servers.shared.errors import NotFoundError
from mcp_servers.us_market.edgar_client import EdgarClient


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_resolve_cik_for_aapl() -> None:
    async with EdgarClient() as c:
        cik = await c.resolve_cik("AAPL")
    assert cik == "0000320193"


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_resolve_cik_for_unknown_raises() -> None:
    async with EdgarClient() as c:
        with pytest.raises(NotFoundError):
            await c.resolve_cik("ZZZZQQQQ")
