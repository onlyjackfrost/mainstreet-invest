"""TW market MCP server entrypoint.

Run as: ``uv run mainstreet-tw`` or ``python -m mcp_servers.tw_market.server``.
"""

from __future__ import annotations

import asyncio
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from . import tools as tw_tools

_SERVER: Server[Any] = Server("mainstreet-tw")


@_SERVER.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_company_profile",
            description="Fetch company profile for a TW listed company (TWSE).",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "TW ticker, e.g. '2330' or '2330.TW'",
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_monthly_revenue",
            description="Fetch up to n recent monthly revenues (with YoY%, MoM%) for a TW company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "n": {"type": "integer", "default": 24, "minimum": 1, "maximum": 60},
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_financial_statements",
            description="Fetch quarterly income/balance/cashflow statements for a TW company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "statement_type": {
                        "type": "string",
                        "enum": ["income", "balance", "cashflow"],
                    },
                    "n": {"type": "integer", "default": 8, "minimum": 1, "maximum": 20},
                },
                "required": ["ticker", "statement_type"],
            },
        ),
        Tool(
            name="get_dividend_history",
            description="Fetch up to N years of cash + stock dividend history for a TW company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "years": {
                        "type": "integer",
                        "default": 10,
                        "minimum": 1,
                        "maximum": 30,
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_etf_holdings",
            description=(
                "Fetch top holdings of a TW-listed ETF (e.g. 0050, 006208). "
                "Sourced from Yahoo Finance; returns top ~10 positions only."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "TW ETF ticker, e.g. '0050' or '0050.TW'",
                    },
                },
                "required": ["ticker"],
            },
        ),
        Tool(
            name="get_material_announcements",
            description=(
                "Fetch MOPS material announcements (重大訊息) for a TW company "
                "since an ISO date. Returns subject + deep-link to MOPS detail page."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "TW ticker, e.g. '2330' or '2330.TW'",
                    },
                    "since": {
                        "type": "string",
                        "description": "Lower-bound ISO date YYYY-MM-DD (inclusive)",
                    },
                },
                "required": ["ticker", "since"],
            },
        ),
        Tool(
            name="get_earnings_call_materials",
            description=(
                "Fetch MOPS earnings-call (法人說明會) materials for a TW "
                "company in a given AD year. Returns date, title, PDF URL "
                "(if available), and inferred quarter for each meeting."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "TW ticker, e.g. '2330' or '2330.TW'",
                    },
                    "year": {
                        "type": "integer",
                        "description": "AD year (e.g. 2025); converted to ROC民國 internally",
                    },
                },
                "required": ["ticker", "year"],
            },
        ),
        Tool(
            name="screen_by_fundamentals",
            description=(
                "Screen TW listed companies by fundamental filters (latest "
                "monthly revenue YoY %, industry substring) using cached TWSE "
                "open data. Returns ranked hits sorted by YoY % descending."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "min_latest_monthly_yoy_pct": {
                        "type": "number",
                        "description": (
                            "Keep only companies whose latest monthly revenue "
                            "YoY % is >= this value."
                        ),
                    },
                    "industry_contains": {
                        "type": "string",
                        "description": (
                            "Case-insensitive substring match on the company "
                            "industry field (產業別)."
                        ),
                    },
                    "limit": {
                        "type": "integer",
                        "default": 50,
                        "minimum": 1,
                        "maximum": 500,
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="get_price_history",
            description="Fetch OHLCV daily bars for a TW ticker via yfinance (Yahoo Finance).",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {
                        "type": "string",
                        "description": "TW ticker, e.g. '2330' or '2330.TW'",
                    },
                    "period": {
                        "type": "string",
                        "default": "3mo",
                        "enum": [
                            "1mo",
                            "3mo",
                            "6mo",
                            "1y",
                            "2y",
                            "5y",
                            "10y",
                            "ytd",
                            "max",
                        ],
                    },
                },
                "required": ["ticker"],
            },
        ),
    ]


@_SERVER.call_tool()  # type: ignore[untyped-decorator]
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    if name == "get_company_profile":
        result = await tw_tools.get_company_profile(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    if name == "get_monthly_revenue":
        rev = await tw_tools.get_monthly_revenue(
            ticker=arguments["ticker"], n=arguments.get("n", 24)
        )
        return [TextContent(type="text", text=rev.model_dump_json(indent=2))]
    if name == "get_financial_statements":
        stmt = await tw_tools.get_financial_statements(
            ticker=arguments["ticker"],
            statement_type=arguments["statement_type"],
            n=arguments.get("n", 8),
        )
        return [TextContent(type="text", text=stmt.model_dump_json(indent=2))]
    if name == "get_dividend_history":
        div = await tw_tools.get_dividend_history(
            ticker=arguments["ticker"], years=arguments.get("years", 10)
        )
        return [TextContent(type="text", text=div.model_dump_json(indent=2))]
    if name == "get_etf_holdings":
        eh = await tw_tools.get_etf_holdings(ticker=arguments["ticker"])
        return [TextContent(type="text", text=eh.model_dump_json(indent=2))]
    if name == "get_material_announcements":
        ann = await tw_tools.get_material_announcements(
            ticker=arguments["ticker"], since=arguments["since"]
        )
        return [TextContent(type="text", text=ann.model_dump_json(indent=2))]
    if name == "get_earnings_call_materials":
        ecm = await tw_tools.get_earnings_call_materials(
            ticker=arguments["ticker"], year=arguments["year"]
        )
        return [TextContent(type="text", text=ecm.model_dump_json(indent=2))]
    if name == "screen_by_fundamentals":
        screen = await tw_tools.screen_by_fundamentals(
            min_latest_monthly_yoy_pct=arguments.get("min_latest_monthly_yoy_pct"),
            industry_contains=arguments.get("industry_contains"),
            limit=arguments.get("limit", 50),
        )
        return [TextContent(type="text", text=screen.model_dump_json(indent=2))]
    if name == "get_price_history":
        hist = await tw_tools.get_price_history(
            ticker=arguments["ticker"], period=arguments.get("period", "3mo")
        )
        return [TextContent(type="text", text=hist.model_dump_json(indent=2))]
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
