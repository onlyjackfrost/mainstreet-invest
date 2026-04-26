# mainstreet-invest

> ⚠️ **Disclaimer:** This tool produces research observations, not investment advice. It does not connect to brokers and does not execute trades. All buy/sell decisions are made by you.

AI research-assist toolkit for everyday long-term investors using an index-core + satellite stock-picking strategy across Taiwan and US markets. Built on Claude Code, MCP servers, and free public data sources.

## Status

🚧 v0.1.0 — under active development. See [`docs/superpowers/specs/`](docs/superpowers/specs/) for design and [`docs/superpowers/plans/`](docs/superpowers/plans/) for in-flight implementation plans.

## What's in here today (v0.1.0)

Two read-only MCP servers exposing free public-data tools for Claude Desktop:

### `mainstreet-tw` — Taiwan market

- `get_company_profile`, `get_monthly_revenue`, `get_financial_statements`,
  `get_dividend_history`, `get_price_history`, `get_etf_holdings`,
  `get_material_announcements`, `get_earnings_call_materials`,
  `screen_by_fundamentals`

Sources: TWSE OpenAPI · MOPS 公開資訊觀測站 · yfinance.

### `mainstreet-us` — US market

- `get_company_profile`, `get_financials`, `get_sec_filing`,
  `get_price_history`, `get_etf_holdings`, `get_insider_trades`,
  `get_earnings_press_release`

Sources: SEC EDGAR · yfinance.

## Quickstart

```bash
# Requires Python 3.12 and uv (https://github.com/astral-sh/uv)
uv sync --all-extras
uv run pytest                                  # ≥ 80% coverage
uv run python scripts/verify_setup.py          # live smoke test, prints "OK"
```

Then see [`docs/claude-desktop-setup.md`](docs/claude-desktop-setup.md) for wiring the
MCP servers into Claude Desktop.

## Architecture

See [`docs/architecture/data-flow.md`](docs/architecture/data-flow.md) for module
relationships, caching, rate-limit budgets, and the error hierarchy.

## Known data limitations

The free public-data APIs we depend on have known shape constraints. These shape
the surface area of v0.1.0 and motivate the v1.5 roadmap:

- **TWSE OpenAPI is "snapshot only".** The `opendata/*` datasets we use return
  only the **most recent record per company** — not historical series. So
  `get_monthly_revenue` returns the latest month, `get_financial_statements`
  the latest quarter, and `get_dividend_history` the latest dividend
  resolution. The `n` / `years` parameters cap the slice for forward
  compatibility but do not back-fill history. TWSE OpenAPI also does **not**
  expose cashflow statements (`get_financial_statements("cashflow")` raises a
  clear error).
- **ETF constituents are top-10 only.** Both TW and US ETF holdings come from
  yfinance's `funds_data.top_holdings`, which Yahoo limits to ~10 positions.
  Full constituent lists require scraping issuer sites and are out of scope.
- **MOPS is real-time but limited.** `get_material_announcements` and
  `get_earnings_call_materials` hit MOPS's modern JSON API (full multi-period
  detail). Dividend / financial history series are not exposed there.
- **yfinance is not VCR-recordable.** It uses `curl_cffi` (TLS impersonation)
  which `vcrpy` cannot intercept; yfinance-backed tests therefore use
  monkeypatched fakes rather than cassettes.
- **EDGAR rate-limits anonymous traffic.** Set `EDGAR_CONTACT_EMAIL` to a real
  address before running against EDGAR in production.

A planned v1.5 layer adds **FinMind free tier** as a richer TWSE backend,
fixing the historical-series gap for monthly revenue, full quarterly
financials (including cashflow), and dividend history.

## What's coming next

See [`docs/superpowers/specs/2026-04-25-mainstreet-invest-design.md`](docs/superpowers/specs/2026-04-25-mainstreet-invest-design.md)
for the full v1 design.

- **P3:** `portfolio` MCP server + `log-trade` and `etf-health-check` skills
- **P4:** 5 remaining skills (DD x2 / industry-watch / earnings-watch / annual-portfolio-review)
- **v1.5:** FinMind-backed historical TWSE data
- **v2:** multi-agent orchestrator (LangGraph)

## License

MIT
