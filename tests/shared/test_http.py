"""Tests for the shared httpx client factory."""

from __future__ import annotations

from pathlib import Path

import pytest
import respx
from httpx import Response

from mcp_servers.shared.http import build_client, default_user_agent


def test_default_user_agent_identifies_project() -> None:
    ua = default_user_agent("tw_market")
    assert "mainstreet-invest" in ua
    assert "tw_market" in ua


@pytest.mark.asyncio
@respx.mock
async def test_client_includes_user_agent() -> None:
    route = respx.get("https://example.com/x").mock(
        return_value=Response(200, json={"ok": True}),
    )
    async with build_client(scope="tw_market") as client:
        r = await client.get("https://example.com/x")
    assert r.status_code == 200
    assert route.called
    sent_ua = route.calls.last.request.headers["user-agent"]
    assert "mainstreet-invest" in sent_ua
    assert "tw_market" in sent_ua


@pytest.mark.asyncio
@respx.mock
async def test_client_caches_repeated_get(tmp_path: Path) -> None:
    # Cache-Control: max-age=86400 is required so hishel's RFC-compliant
    # SpecificationPolicy actually stores the response. Real upstreams
    # (SEC EDGAR, TWSE OpenAPI, etc.) usually return cache directives;
    # for unit tests we set them explicitly.
    route = respx.get("https://example.com/y").mock(
        return_value=Response(
            200,
            json={"v": 1},
            headers={"Cache-Control": "max-age=86400"},
        ),
    )
    async with build_client(scope="tw_market", cache_dir=tmp_path) as client:
        r1 = await client.get("https://example.com/y")
        r2 = await client.get("https://example.com/y")
    assert r1.status_code == 200
    assert r2.status_code == 200
    # Second call should be served from cache; upstream hit only once.
    assert route.call_count == 1
