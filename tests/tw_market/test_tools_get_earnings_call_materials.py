"""Tests for the ``get_earnings_call_materials`` MCP tool wrapper.

Sourced from MOPS' redesigned (2024+) SPA gateway
(``/mops/api/redirectToOld``) which proxies the legacy
``ajax_t100sb02_1`` ("法人說明會一覽表") HTML report - replayed via VCR.
"""

from __future__ import annotations

import pytest

from mcp_servers.tw_market.schemas import EarningsCallMaterials
from mcp_servers.tw_market.tools import get_earnings_call_materials


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_earnings_call_materials_2330() -> None:
    m = await get_earnings_call_materials(ticker="2330.TW", year=2025)
    assert isinstance(m, EarningsCallMaterials)
    assert m.ticker == "2330.TW"
    assert m.year == 2025
    assert isinstance(m.materials, list)
    if m.materials:
        first = m.materials[0]
        # ISO date format
        assert (
            len(first.date) == 10 and first.date[4] == "-" and first.date[7] == "-"
        )
        assert first.title
        # quarter, when present, is in 1..4
        if first.quarter is not None:
            assert 1 <= first.quarter <= 4
        # pdf_url, when present, points at the legacy FileDownLoad endpoint
        if first.pdf_url is not None:
            assert "FileDownLoad" in first.pdf_url
            assert ".pdf" in first.pdf_url.lower()
