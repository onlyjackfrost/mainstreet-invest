"""Verify MCP servers can be imported and answer a sample call.

Run: ``uv run python scripts/verify_setup.py``

Hits live TWSE OpenAPI and SEC EDGAR. No API keys required.
"""

from __future__ import annotations

import asyncio

from mcp_servers.tw_market.tools import get_company_profile as tw_profile
from mcp_servers.us_market.tools import get_company_profile as us_profile


async def main() -> None:
    print("[1/2] tw_market: fetching 2330.TW profile...")
    tw = await tw_profile(ticker="2330.TW")
    print(f"  -> {tw.ticker} {tw.name_zh} ({tw.industry})")
    print("[2/2] us_market: fetching AAPL profile...")
    us = await us_profile(ticker="AAPL")
    print(f"  -> {us.ticker} {us.name} (CIK {us.cik})")
    print("OK")


if __name__ == "__main__":
    asyncio.run(main())
