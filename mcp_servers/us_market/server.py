"""US market MCP server entrypoint.

Run as: ``uv run mainstreet-us`` or ``python -m mcp_servers.us_market.server``.
"""

from __future__ import annotations

import asyncio
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from . import tools as us_tools

_SERVER: Server[Any] = Server("mainstreet-us")


@_SERVER.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_company_profile",
            description="Fetch company profile for a US listed company (SEC EDGAR).",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "US ticker, e.g. 'AAPL'",
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_financials",
            description=(
                "Fetch annual or quarterly income-statement financials for a US "
                "company (yfinance)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "period": {
                        "type": "string",
                        "enum": ["annual", "quarterly"],
                        "default": "annual",
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_price_history",
            description="Fetch daily OHLCV bars for a US ticker via yfinance.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "period": {
                        "type": "string",
                        "default": "3mo",
                        "enum": ["1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"],
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_etf_holdings",
            description="Fetch top-10 holdings of a US ETF via yfinance.",
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_insider_trades",
            description=(
                "Fetch most recent insider Form 4 filings for a US company "
                "(metadata + URLs)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "n": {
                        "type": "integer",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 50,
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_earnings_press_release",
            description=(
                "Fetch recent earnings dates and EPS surprise for a US company "
                "(yfinance)."
            ),
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_sec_filing",
            description=(
                "Fetch most recent SEC filings (10-K/10-Q/8-K/DEF 14A) for a US company."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "form_type": {"type": "string"},
                    "n": {
                        "type": "integer",
                        "default": 4,
                        "minimum": 1,
                        "maximum": 20,
                    },
                },
                "required": ["ticker", "form_type"],
            },
        ),
    ]


@_SERVER.call_tool()  # type: ignore[untyped-decorator]
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "get_company_profile":
        result = await us_tools.get_company_profile(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    if name == "get_financials":
        fin = await us_tools.get_financials(
            ticker=arguments["ticker"],
            period=arguments.get("period", "annual"),
        )
        return [TextContent(type="text", text=fin.model_dump_json(indent=2))]
    if name == "get_price_history":
        hist = await us_tools.get_price_history(
            ticker=arguments["ticker"], period=arguments.get("period", "3mo")
        )
        return [TextContent(type="text", text=hist.model_dump_json(indent=2))]
    if name == "get_etf_holdings":
        holdings = await us_tools.get_etf_holdings(ticker=arguments["ticker"])
        return [TextContent(type="text", text=holdings.model_dump_json(indent=2))]
    if name == "get_insider_trades":
        trades = await us_tools.get_insider_trades(
            ticker=arguments["ticker"], n=arguments.get("n", 10)
        )
        return [TextContent(type="text", text=trades.model_dump_json(indent=2))]
    if name == "get_earnings_press_release":
        releases = await us_tools.get_earnings_press_release(ticker=arguments["ticker"])
        return [TextContent(type="text", text=releases.model_dump_json(indent=2))]
    if name == "get_sec_filing":
        filings = await us_tools.get_sec_filing(
            ticker=arguments["ticker"],
            form_type=arguments["form_type"],
            n=arguments.get("n", 4),
        )
        return [TextContent(type="text", text=filings.model_dump_json(indent=2))]
    raise ValueError(f"unknown tool: {name}")


async def _run() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await _SERVER.run(
            read_stream,
            write_stream,
            _SERVER.create_initialization_options(),
        )


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
