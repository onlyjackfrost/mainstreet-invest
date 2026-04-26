"""Tests for the ``get_material_announcements`` MCP tool wrapper.

Sourced from MOPS' redesigned (2024+) JSON API at
``https://mops.twse.com.tw/mops/api/t05st01`` - replayed via VCR.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from mcp_servers.tw_market.schemas import Announcements
from mcp_servers.tw_market.tools import get_material_announcements


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_material_announcements_2330() -> None:
    since = (date.today() - timedelta(days=180)).isoformat()
    a = await get_material_announcements(ticker="2330.TW", since=since)
    assert isinstance(a, Announcements)
    assert a.ticker == "2330.TW"
    assert isinstance(a.items, list)
    if a.items:
        item = a.items[0]
        assert item.date
        assert item.subject
        # ISO date format
        assert len(item.date) == 10 and item.date[4] == "-" and item.date[7] == "-"
        # since-window filter must hold
        assert item.date >= since
