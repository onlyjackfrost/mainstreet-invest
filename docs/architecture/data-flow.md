# Data flow & module relationships

```
                     ┌────────────────────────────────────────────────┐
                     │                Claude Desktop                  │
                     │    (or any MCP-compatible client / CLI)        │
                     └───────────────┬────────────────┬───────────────┘
                                     │ stdio          │ stdio
                       ┌─────────────▼────────┐  ┌────▼──────────────┐
                       │   mainstreet-tw      │  │   mainstreet-us   │
                       │   MCP server         │  │   MCP server      │
                       │   (mcp_servers/      │  │   (mcp_servers/   │
                       │    tw_market)        │  │    us_market)     │
                       └─┬────────┬─────────┬─┘  └─┬────────┬────────┘
                         │        │         │      │        │
                  ┌──────▼──┐ ┌───▼────┐  ┌─▼──────▼──┐  ┌──▼─────────┐
                  │TwseClient│ │MopsCli │  │ yfinance  │  │EdgarClient │
                  │TWSE      │ │MOPS    │  │(threadpool│  │SEC EDGAR   │
                  │OpenAPI   │ │JSON API│  │ wrapped)  │  │            │
                  └─────┬────┘ └────┬───┘  └─────┬─────┘  └──────┬─────┘
                        │           │            │               │
                        └───────────┴───────┬────┴───────────────┘
                                            │ httpx + hishel cache + token bucket
                                            ▼
                                  ┌────────────────────┐
                                  │ mcp_servers.shared │
                                  │ http / cache /     │
                                  │ ratelimit / errors │
                                  │ logger / schemas   │
                                  └────────────────────┘
```

## Layering

- **Server entrypoint** (`server.py`) — registers MCP `Tool` definitions and
  routes `call_tool(name, arguments)` to the per-tool async function. One per
  market.
- **Tools** (`tools.py`) — async functions returning Pydantic models. The
  MCP-facing surface; one function per registered tool.
- **Clients** (`*_client.py`) — per-data-source. Handle URLs, rate limits,
  HTTP error mapping, and pagination quirks. Return raw dicts.
- **Shared infra** (`mcp_servers/shared/`) — HTTP factory, async token bucket
  rate limiter, base Pydantic schemas, error hierarchy, scoped logger.

Dependency direction: `server -> tools -> clients -> shared`.

## Caching

- All HTTP responses go through a hishel SQLite cache stored at
  `~/.mainstreet-invest/.cache/http/hishel_cache.db` (1-day default TTL).
  The cache respects RFC 9111 `Cache-Control` directives sent by upstreams.
- VCR cassettes (`tests/cassettes/`) replay recorded responses in tests; CI
  never touches the network.
- The `isolate_http_cache` autouse fixture in `tests/conftest.py` redirects
  hishel into a per-test `tmp_path` so cache hits don't mask the requests
  VCR needs to record.

## Rate limits

| Source | Rate | Burst | Notes |
|---|---|---|---|
| TWSE OpenAPI | 3 req/s | 3 | Conservative; TWSE has no published policy. |
| MOPS | 2 req/s | 2 | HTML/JSON SPA backend; gentler. |
| EDGAR | 8 req/s | 8 | Under SEC's 10 req/s policy. |
| yfinance | bounded by yfinance | n/a | Sync calls in `asyncio.to_thread`. |

All limiters are async token-buckets in `mcp_servers/shared/ratelimit.py`.

## Errors

`MainstreetError` hierarchy (`mcp_servers/shared/errors.py`):

- `DataSourceError` — upstream HTTP / parse failure.
  - `RateLimitError` — 429 with optional `retry_after_seconds`.
- `NotFoundError` — ticker / resource doesn't exist upstream.
- `ValidationError` — local payload validation.

Tools surface these as MCP tool errors; clients raise them at the boundary
between the network and the application.

## yfinance & VCR

yfinance ≥ 1.0 is built on `curl_cffi` (TLS-impersonating libcurl). vcrpy
patches stdlib socket/http and urllib3 — it cannot intercept curl_cffi.
yfinance-backed tools therefore use **monkeypatched fakes** in tests, not
VCR cassettes. The pattern (`tests/tw_market/test_tools_get_price_history.py`)
substitutes `yf.Ticker` with a class returning a deterministic synthetic
DataFrame. EDGAR-backed tools use VCR normally.

## EDGAR User-Agent

SEC's Akamai edge rejects requests without an identifying User-Agent.
`mcp_servers/us_market/edgar_client.py` overrides the shared default with
`mainstreet-invest/0.1.0 <EDGAR_CONTACT_EMAIL>`; set the env var to a real
address before deploying. The placeholder works for local development but
SEC may rate-limit or block it under load.
