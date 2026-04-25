# mainstreet-invest

> ⚠️ **Disclaimer:** This tool produces research observations, not investment advice. It does not connect to brokers and does not execute trades. All buy/sell decisions are made by you.

AI research-assist toolkit for everyday long-term investors using an index-core + satellite stock-picking strategy across Taiwan and US markets. Built on Claude Code, MCP servers, and free public data sources.

## Status

🚧 v0.1.0 — under active development. See [`docs/superpowers/specs/`](docs/superpowers/specs/) for design and [`docs/superpowers/plans/`](docs/superpowers/plans/) for in-flight implementation plans.

## Quickstart

```bash
# Requires Python 3.12 and uv (https://github.com/astral-sh/uv)
uv sync --all-extras
uv run pytest
```

See [`docs/claude-desktop-setup.md`](docs/claude-desktop-setup.md) for wiring MCP servers into Claude Desktop.

## License

MIT
