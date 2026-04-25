"""Tests for the TWSE OpenAPI client.

These tests use VCR cassettes (via ``pytest-recording``) to record live TWSE
responses on first run and replay them on subsequent runs.
"""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.twse_client import TwseClient


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_fetch_company_profile_returns_dict() -> None:
    async with TwseClient() as client:
        profile = await client.fetch_company_profile("2330")
    assert profile["公司代號"] == "2330"
    assert "公司名稱" in profile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_fetch_unknown_ticker_raises_not_found() -> None:
    from mcp_servers.shared.errors import NotFoundError

    async with TwseClient() as client:
        with pytest.raises(NotFoundError):
            await client.fetch_company_profile("9999")


@pytest.mark.asyncio
async def test_strip_tw_suffix() -> None:
    assert TwseClient._normalize_ticker("2330.TW") == "2330"
    assert TwseClient._normalize_ticker("2330") == "2330"
