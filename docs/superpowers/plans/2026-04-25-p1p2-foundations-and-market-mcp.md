# P1+P2: Foundations & Market MCP Servers — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bootstrap the `mainstreet-invest` repo and ship two read-only MCP servers (`tw_market`, `us_market`) so a user can query Taiwan and US stock fundamentals from Claude Desktop.

**Architecture:** Python 3.12 project managed by `uv`. Shared base library (`mcp_servers/shared`) provides HTTP cache (hishel + SQLite), token-bucket rate limiter, Pydantic v2 schemas, and structured errors. Two MCP servers built on `mcp` (Anthropic official SDK), each exposing read-only tools backed by free data sources: TWSE OpenAPI + MOPS + yfinance for TW; SEC EDGAR + yfinance for US. All tools return Pydantic-typed responses; all I/O is cached and rate-limited; tests use `vcrpy` for recorded API responses.

**Tech Stack:** Python 3.12 · `uv` · `ruff` · `mypy --strict` · `pytest` + `pytest-asyncio` · `vcrpy` · `mcp` SDK · `httpx` · `hishel` · `pydantic` v2 · `yfinance` · `beautifulsoup4` (MOPS HTML parsing) · `pypdf` (MOPS PDF) · GitHub Actions

**Reference spec:** [`docs/superpowers/specs/2026-04-25-mainstreet-invest-design.md`](../specs/2026-04-25-mainstreet-invest-design.md)

---

## Section 0 — Patterns Reference

These patterns recur in every MCP tool task. Read once; each task below applies them.

### Standard MCP tool layout

```python
# In mcp_servers/<market>/tools.py
from mcp.server import Server
from .schemas import SomeOutput
from .clients import some_client

async def tool_impl(server: Server, ticker: str) -> SomeOutput:
    """Tool docstring becomes the MCP tool description."""
    raw = await some_client.fetch(ticker)
    return SomeOutput.model_validate(raw)
```

### Standard test layout (VCR)

```python
# In tests/<market>/test_<tool>.py
import pytest
from mcp_servers.<market>.tools import tool_impl

@pytest.mark.vcr
async def test_tool_returns_typed_response():
    result = await tool_impl(ticker="2330.TW")
    assert result.ticker == "2330.TW"
    assert result.expected_field is not None
```

### Standard commit message

`feat(<scope>): <description>` — e.g. `feat(tw_market): add get_company_profile tool`.

---

## File Structure (target end state for this plan)

```
mainstreet-invest/
├── README.md                                # Quickstart + 不構成投資建議聲明
├── LICENSE                                   # MIT
├── pyproject.toml                            # uv + ruff + mypy + pytest config
├── .python-version                           # 3.12
├── .gitignore
├── .github/workflows/ci.yml                  # lint + type + test
├── docs/
│   ├── superpowers/{specs,plans}/            # spec + this plan
│   ├── architecture/data-flow.md             # module relationship diagram
│   └── claude-desktop-setup.md               # how to wire MCP servers
├── mcp_servers/
│   ├── __init__.py
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── cache.py                          # hishel + SQLite TTL cache
│   │   ├── ratelimit.py                      # async token bucket
│   │   ├── schemas.py                        # Pydantic base types (Ticker, Money, FinancialPeriod)
│   │   ├── errors.py                         # MainstreetError hierarchy
│   │   └── http.py                           # httpx client factory (cache + UA + retry)
│   ├── tw_market/
│   │   ├── __init__.py
│   │   ├── server.py                         # MCP server entry (`python -m mcp_servers.tw_market`)
│   │   ├── schemas.py                        # tool I/O types
│   │   ├── twse_client.py                    # TWSE OpenAPI
│   │   ├── mops_client.py                    # MOPS scraper
│   │   ├── yfinance_client.py                # yfinance for TW
│   │   └── tools.py                          # 9 tool functions
│   └── us_market/
│       ├── __init__.py
│       ├── server.py
│       ├── schemas.py
│       ├── edgar_client.py
│       ├── yfinance_client.py
│       └── tools.py                          # 7 tool functions
├── tests/
│   ├── conftest.py                           # VCR + httpx fixtures
│   ├── shared/{test_cache,test_ratelimit,test_schemas,test_errors}.py
│   ├── tw_market/{test_*}.py
│   ├── us_market/{test_*}.py
│   └── cassettes/                            # VCR recordings
└── scripts/verify_setup.py                   # smoke test for new clones
```

---

## Task Map

| # | Task | Outcome |
|---|---|---|
| 1 | Repo init + pyproject + .python-version + LICENSE + README skeleton | `uv sync` works; empty repo committed |
| 2 | `.gitignore` + GitHub Actions CI | CI runs lint + type + test on PR |
| 3 | Shared schemas (`Ticker`, `Money`, `FinancialPeriod`, etc.) | Tested Pydantic types |
| 4 | Shared error hierarchy | `MainstreetError` + subclasses |
| 5 | Shared HTTP client + cache | httpx + hishel SQLite-backed |
| 6 | Shared token-bucket rate limiter | Async, configurable per-host |
| 7 | Shared logging | Local-only, structured |
| 8 | tw_market: TWSE OpenAPI client | Typed wrapper for stock-day endpoint (used as base) |
| 9 | tw_market: MCP server skeleton + first tool `get_company_profile` | Server boots in Claude Desktop; first tool works |
| 10 | tw_market: `get_monthly_revenue` | TWSE 月營收 24 期 |
| 11 | tw_market: `get_financial_statements` | TWSE 季報 |
| 12 | tw_market: `get_dividend_history` | TWSE 股利 10 年 |
| 13 | tw_market: `get_price_history` (via yfinance) | OHLCV |
| 14 | tw_market: `get_etf_holdings` | TWSE ETF 持股 |
| 15 | tw_market: `get_material_announcements` | MOPS 重訊 |
| 16 | tw_market: `get_earnings_call_materials` | MOPS 法說會 |
| 17 | tw_market: `screen_by_fundamentals` | Local cache filter |
| 18 | us_market: EDGAR client + MCP skeleton + `get_company_profile` | Server boots; first US tool works |
| 19 | us_market: `get_financials` | yfinance financials |
| 20 | us_market: `get_sec_filing` | EDGAR 10-K/10-Q/8-K/DEF 14A |
| 21 | us_market: `get_price_history` | yfinance OHLCV |
| 22 | us_market: `get_etf_holdings` | yfinance ETF |
| 23 | us_market: `get_insider_trades` | EDGAR Form 4 |
| 24 | us_market: `get_earnings_press_release` | yfinance + IR pages |
| 25 | Claude Desktop wiring + smoke test script | `mcp-config.json` snippet documented |
| 26 | README polish + architecture doc + final coverage check | `pytest --cov` ≥ 80% |

---

## Task 1: Repo bootstrap (pyproject, license, python version, README skeleton)

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `LICENSE`
- Create: `README.md`

- [ ] **Step 1: Create `.python-version`**

```
3.12
```

- [ ] **Step 2: Create `pyproject.toml`**

```toml
[project]
name = "mainstreet-invest"
version = "0.1.0"
description = "AI research-assist toolkit for everyday long-term investors (TW + US)"
readme = "README.md"
requires-python = ">=3.12"
license = { text = "MIT" }
authors = [{ name = "Mainstreet Invest contributors" }]
dependencies = [
    "mcp>=1.0.0",
    "httpx>=0.27",
    "hishel>=0.0.30",
    "pydantic>=2.7",
    "yfinance>=0.2.40",
    "beautifulsoup4>=4.12",
    "pypdf>=4.2",
    "anthropic>=0.34",
]

[project.optional-dependencies]
dev = [
    "ruff>=0.5",
    "mypy>=1.10",
    "pytest>=8.2",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5.0",
    "vcrpy>=6.0",
    "respx>=0.21",
]

[project.scripts]
mainstreet-tw = "mcp_servers.tw_market.server:main"
mainstreet-us = "mcp_servers.us_market.server:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["mcp_servers"]

[tool.ruff]
line-length = 100
target-version = "py312"
[tool.ruff.lint]
select = ["E", "F", "I", "N", "B", "UP", "RUF"]

[tool.mypy]
python_version = "3.12"
strict = true
plugins = ["pydantic.mypy"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-ra --cov=mcp_servers --cov-report=term-missing"
```

- [ ] **Step 3: Create `LICENSE` (MIT)**

```
MIT License

Copyright (c) 2026 Mainstreet Invest contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 4: Create `README.md` skeleton**

```markdown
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
```

- [ ] **Step 5: Run `uv sync` to verify**

Run: `uv sync --all-extras`
Expected: succeeds, creates `.venv/` and `uv.lock`.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml .python-version LICENSE README.md uv.lock
git commit -m "chore: bootstrap repo with pyproject, license, README"
```

---

## Task 2: GitHub Actions CI

**Files:**
- Create: `.github/workflows/ci.yml`

(`.gitignore` was bootstrapped on main before worktree setup. Verify it includes Python, editor, OS, .worktrees, .cache, and `!tests/cassettes/` entries; if anything is missing, append it.)

- [ ] **Step 1: Verify `.gitignore` already exists with Python + worktrees + cache + VCR-cassettes-allowed entries**

Run: `cat .gitignore | grep -E "__pycache__|\.worktrees|\.cache|tests/cassettes"`
Expected: 4 matching lines.

- [ ] **Step 2: Create `.github/workflows/ci.yml`**

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v3
        with:
          enable-cache: true
      - name: Set up Python
        run: uv python install 3.12
      - name: Install deps
        run: uv sync --all-extras
      - name: Lint
        run: uv run ruff check .
      - name: Format check
        run: uv run ruff format --check .
      - name: Type check
        run: uv run mypy mcp_servers
      - name: Test
        run: uv run pytest --cov-fail-under=80
```

- [ ] **Step 3: Run lint locally to verify**

Run: `uv run ruff check . && uv run ruff format --check .`
Expected: passes (no Python files yet, so no findings).

- [ ] **Step 4: Commit**

```bash
git add .github
git commit -m "ci: add ruff + mypy + pytest GitHub Actions workflow"
```

---

## Task 3: Shared Pydantic schemas

**Files:**
- Create: `mcp_servers/__init__.py`
- Create: `mcp_servers/shared/__init__.py`
- Create: `mcp_servers/shared/schemas.py`
- Test: `tests/__init__.py`, `tests/shared/__init__.py`, `tests/shared/test_schemas.py`

- [ ] **Step 1: Create empty package files**

```python
# mcp_servers/__init__.py
# (empty)
```

```python
# mcp_servers/shared/__init__.py
# (empty)
```

```python
# tests/__init__.py
# (empty)
```

```python
# tests/shared/__init__.py
# (empty)
```

- [ ] **Step 2: Write failing tests**

```python
# tests/shared/test_schemas.py
import pytest
from datetime import date
from decimal import Decimal
from pydantic import ValidationError

from mcp_servers.shared.schemas import (
    Ticker,
    Money,
    Currency,
    FinancialPeriod,
    Market,
)


class TestTicker:
    def test_tw_ticker_normalizes_to_uppercase_with_suffix(self):
        t = Ticker(symbol="2330.tw")
        assert t.symbol == "2330.TW"
        assert t.market == Market.TW

    def test_us_ticker_no_suffix(self):
        t = Ticker(symbol="aapl")
        assert t.symbol == "AAPL"
        assert t.market == Market.US

    def test_dot_b_us_ticker_supported(self):
        t = Ticker(symbol="BRK.B")
        assert t.symbol == "BRK.B"
        assert t.market == Market.US

    def test_invalid_ticker_rejected(self):
        with pytest.raises(ValidationError):
            Ticker(symbol="")


class TestMoney:
    def test_money_with_currency(self):
        m = Money(amount=Decimal("142.50"), currency=Currency.TWD)
        assert m.amount == Decimal("142.50")
        assert m.currency == Currency.TWD

    def test_money_serializes_amount_as_string(self):
        m = Money(amount=Decimal("142.50"), currency=Currency.USD)
        dumped = m.model_dump(mode="json")
        assert dumped["amount"] == "142.50"


class TestFinancialPeriod:
    def test_quarterly_period(self):
        p = FinancialPeriod(year=2025, quarter=3)
        assert str(p) == "2025Q3"

    def test_annual_period(self):
        p = FinancialPeriod(year=2025, quarter=None)
        assert str(p) == "2025"

    def test_invalid_quarter_rejected(self):
        with pytest.raises(ValidationError):
            FinancialPeriod(year=2025, quarter=5)
```

- [ ] **Step 3: Run tests; verify they fail**

Run: `uv run pytest tests/shared/test_schemas.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 4: Implement `schemas.py`**

```python
# mcp_servers/shared/schemas.py
"""Pydantic v2 base schemas shared across all MCP servers."""
from __future__ import annotations

from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Market(str, Enum):
    TW = "TW"
    US = "US"


class Currency(str, Enum):
    TWD = "TWD"
    USD = "USD"
    EUR = "EUR"
    JPY = "JPY"


class Ticker(BaseModel):
    """Normalized ticker symbol. TW symbols carry `.TW`/`.TWO` suffix."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(min_length=1, max_length=20)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize(cls, v: str) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("Ticker symbol must be a non-empty string")
        return v.strip().upper()

    @property
    def market(self) -> Market:
        return Market.TW if self.symbol.endswith((".TW", ".TWO")) else Market.US


class Money(BaseModel):
    model_config = ConfigDict(frozen=True)

    amount: Decimal
    currency: Currency

    def model_dump(self, **kwargs):  # type: ignore[override]
        # Force Decimal → str in JSON mode so floats don't lose precision.
        if kwargs.get("mode") == "json":
            data = super().model_dump(**kwargs)
            data["amount"] = str(self.amount)
            return data
        return super().model_dump(**kwargs)


class FinancialPeriod(BaseModel):
    """Annual (quarter=None) or quarterly fiscal period."""

    model_config = ConfigDict(frozen=True)

    year: int = Field(ge=1900, le=2100)
    quarter: int | None = Field(default=None, ge=1, le=4)

    def __str__(self) -> str:
        return f"{self.year}Q{self.quarter}" if self.quarter else str(self.year)
```

- [ ] **Step 5: Run tests; verify pass**

Run: `uv run pytest tests/shared/test_schemas.py -v`
Expected: all PASS.

- [ ] **Step 6: Run mypy**

Run: `uv run mypy mcp_servers/shared/schemas.py`
Expected: `Success: no issues found`.

- [ ] **Step 7: Commit**

```bash
git add mcp_servers tests
git commit -m "feat(shared): add Pydantic base schemas (Ticker, Money, FinancialPeriod)"
```

---

## Task 4: Shared error hierarchy

**Files:**
- Create: `mcp_servers/shared/errors.py`
- Test: `tests/shared/test_errors.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/shared/test_errors.py
import pytest
from mcp_servers.shared.errors import (
    MainstreetError,
    DataSourceError,
    RateLimitError,
    NotFoundError,
    ValidationError as MsValidationError,
)


def test_base_error_is_exception():
    assert issubclass(MainstreetError, Exception)


def test_subclasses_inherit_base():
    for cls in (DataSourceError, RateLimitError, NotFoundError, MsValidationError):
        assert issubclass(cls, MainstreetError)


def test_data_source_error_carries_source_name():
    err = DataSourceError(source="TWSE", message="server returned 503")
    assert err.source == "TWSE"
    assert "TWSE" in str(err)
    assert "503" in str(err)


def test_rate_limit_error_carries_retry_after():
    err = RateLimitError(source="EDGAR", retry_after_seconds=30)
    assert err.retry_after_seconds == 30


def test_not_found_includes_resource():
    err = NotFoundError(resource="ticker", identifier="ZZZZ")
    assert "ticker" in str(err)
    assert "ZZZZ" in str(err)
```

- [ ] **Step 2: Run; verify fail**

Run: `uv run pytest tests/shared/test_errors.py -v`
Expected: FAIL on import.

- [ ] **Step 3: Implement**

```python
# mcp_servers/shared/errors.py
"""Error hierarchy for mainstreet-invest MCP servers."""
from __future__ import annotations


class MainstreetError(Exception):
    """Base for all mainstreet-invest errors."""


class DataSourceError(MainstreetError):
    """Upstream API returned an unexpected response."""

    def __init__(self, source: str, message: str) -> None:
        self.source = source
        super().__init__(f"[{source}] {message}")


class RateLimitError(DataSourceError):
    """Upstream API rate-limited us."""

    def __init__(self, source: str, retry_after_seconds: int | None = None) -> None:
        self.retry_after_seconds = retry_after_seconds
        msg = "rate limit hit"
        if retry_after_seconds is not None:
            msg += f"; retry after {retry_after_seconds}s"
        super().__init__(source=source, message=msg)


class NotFoundError(MainstreetError):
    """Requested resource does not exist upstream."""

    def __init__(self, resource: str, identifier: str) -> None:
        self.resource = resource
        self.identifier = identifier
        super().__init__(f"{resource} not found: {identifier}")


class ValidationError(MainstreetError):
    """Local validation of upstream payload failed."""
```

- [ ] **Step 4: Run; verify pass + mypy**

Run: `uv run pytest tests/shared/test_errors.py -v && uv run mypy mcp_servers/shared/errors.py`
Expected: tests PASS, mypy success.

- [ ] **Step 5: Commit**

```bash
git add mcp_servers/shared/errors.py tests/shared/test_errors.py
git commit -m "feat(shared): add MainstreetError hierarchy"
```

---

## Task 5: Shared HTTP client + cache

**Files:**
- Create: `mcp_servers/shared/http.py`
- Test: `tests/shared/test_http.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/shared/test_http.py
import pytest
import respx
from httpx import Response

from mcp_servers.shared.http import build_client, default_user_agent


def test_default_user_agent_identifies_project():
    ua = default_user_agent("tw_market")
    assert "mainstreet-invest" in ua
    assert "tw_market" in ua


@pytest.mark.asyncio
@respx.mock
async def test_client_includes_user_agent():
    route = respx.get("https://example.com/x").mock(return_value=Response(200, json={"ok": True}))
    async with build_client(scope="tw_market") as client:
        r = await client.get("https://example.com/x")
    assert route.called
    sent_ua = route.calls.last.request.headers["user-agent"]
    assert "mainstreet-invest" in sent_ua


@pytest.mark.asyncio
@respx.mock
async def test_client_caches_repeated_get(tmp_path):
    route = respx.get("https://example.com/y").mock(return_value=Response(200, json={"v": 1}))
    async with build_client(scope="tw_market", cache_dir=tmp_path) as client:
        r1 = await client.get("https://example.com/y")
        r2 = await client.get("https://example.com/y")
    assert r1.status_code == 200
    assert r2.status_code == 200
    # Second call should be served from cache; upstream hit only once.
    assert route.call_count == 1
```

- [ ] **Step 2: Run; verify fail**

Run: `uv run pytest tests/shared/test_http.py -v`
Expected: FAIL on import.

- [ ] **Step 3: Implement**

```python
# mcp_servers/shared/http.py
"""Shared httpx client factory with hishel SQLite cache + UA + retry."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import hishel
import httpx

PROJECT_USER_AGENT = "mainstreet-invest/0.1.0 (https://github.com/your-org/mainstreet-invest)"
DEFAULT_TIMEOUT_S = 15.0
DEFAULT_CACHE_DIR = Path.home() / ".mainstreet-invest" / ".cache" / "http"


def default_user_agent(scope: str) -> str:
    """Per-server UA so SEC etc. can identify which server is calling."""
    return f"{PROJECT_USER_AGENT} scope/{scope}"


def _cache_storage(cache_dir: Path) -> hishel.AsyncSQLiteStorage:
    cache_dir.mkdir(parents=True, exist_ok=True)
    return hishel.AsyncSQLiteStorage(connection=None, ttl=86400)  # 1 day


@asynccontextmanager
async def build_client(
    *,
    scope: str,
    cache_dir: Path | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> AsyncIterator[httpx.AsyncClient]:
    """Async httpx client with hishel cache + UA. Use as `async with build_client(...) as c:`."""
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    storage = _cache_storage(cache_dir)
    transport = hishel.AsyncCacheTransport(transport=httpx.AsyncHTTPTransport(), storage=storage)
    headers = {"User-Agent": default_user_agent(scope), "Accept": "application/json, text/html, */*"}
    async with httpx.AsyncClient(transport=transport, headers=headers, timeout=timeout_s) as client:
        yield client
```

- [ ] **Step 4: Run; verify pass**

Run: `uv run pytest tests/shared/test_http.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mcp_servers/shared/http.py tests/shared/test_http.py
git commit -m "feat(shared): add httpx client factory with hishel cache + UA"
```

---

## Task 6: Shared async token-bucket rate limiter

**Files:**
- Create: `mcp_servers/shared/ratelimit.py`
- Test: `tests/shared/test_ratelimit.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/shared/test_ratelimit.py
import asyncio
import time
import pytest

from mcp_servers.shared.ratelimit import TokenBucket


@pytest.mark.asyncio
async def test_first_request_does_not_block():
    bucket = TokenBucket(rate_per_second=3.0, capacity=3)
    start = time.monotonic()
    await bucket.acquire()
    elapsed = time.monotonic() - start
    assert elapsed < 0.05


@pytest.mark.asyncio
async def test_burst_then_throttle():
    bucket = TokenBucket(rate_per_second=5.0, capacity=2)
    # First two are burst.
    await bucket.acquire()
    await bucket.acquire()
    # Third must wait ~0.2s for refill.
    start = time.monotonic()
    await bucket.acquire()
    elapsed = time.monotonic() - start
    assert 0.15 < elapsed < 0.35


@pytest.mark.asyncio
async def test_concurrent_acquires_serialize():
    bucket = TokenBucket(rate_per_second=10.0, capacity=1)
    start = time.monotonic()
    await asyncio.gather(*(bucket.acquire() for _ in range(3)))
    elapsed = time.monotonic() - start
    # 1 burst + 2 refills ≈ 0.2s
    assert 0.15 < elapsed < 0.45
```

- [ ] **Step 2: Run; verify fail**

Run: `uv run pytest tests/shared/test_ratelimit.py -v`
Expected: FAIL on import.

- [ ] **Step 3: Implement**

```python
# mcp_servers/shared/ratelimit.py
"""Async token-bucket rate limiter."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass


@dataclass
class TokenBucket:
    rate_per_second: float
    capacity: int

    def __post_init__(self) -> None:
        self._tokens: float = float(self.capacity)
        self._last_refill: float = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: float = 1.0) -> None:
        async with self._lock:
            while True:
                now = time.monotonic()
                elapsed = now - self._last_refill
                self._tokens = min(
                    float(self.capacity),
                    self._tokens + elapsed * self.rate_per_second,
                )
                self._last_refill = now
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return
                wait_s = (tokens - self._tokens) / self.rate_per_second
                await asyncio.sleep(wait_s)
```

- [ ] **Step 4: Run; verify pass**

Run: `uv run pytest tests/shared/test_ratelimit.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mcp_servers/shared/ratelimit.py tests/shared/test_ratelimit.py
git commit -m "feat(shared): add async token-bucket rate limiter"
```

---

## Task 7: Shared logging

**Files:**
- Create: `mcp_servers/shared/logging.py`
- Test: `tests/shared/test_logging.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/shared/test_logging.py
import json
import logging
import pytest

from mcp_servers.shared.logging import get_logger


def test_logger_uses_scope_in_name():
    log = get_logger("tw_market")
    assert log.name == "mainstreet.tw_market"


def test_logger_writes_structured_to_handler(caplog):
    log = get_logger("tw_market")
    with caplog.at_level(logging.INFO, logger="mainstreet.tw_market"):
        log.info("fetched", extra={"ticker": "2330.TW", "ms": 120})
    record = caplog.records[-1]
    assert record.message == "fetched"
    assert getattr(record, "ticker") == "2330.TW"
    assert getattr(record, "ms") == 120
```

- [ ] **Step 2: Run; verify fail**

Run: `uv run pytest tests/shared/test_logging.py -v`
Expected: FAIL on import.

- [ ] **Step 3: Implement**

```python
# mcp_servers/shared/logging.py
"""Project-local structured logging. Writes to stderr by default."""
from __future__ import annotations

import logging
import sys

_CONFIGURED: set[str] = set()


def get_logger(scope: str) -> logging.Logger:
    name = f"mainstreet.{scope}"
    log = logging.getLogger(name)
    if name not in _CONFIGURED:
        handler = logging.StreamHandler(sys.stderr)
        formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        handler.setFormatter(formatter)
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = True  # pytest caplog needs propagate
        _CONFIGURED.add(name)
    return log
```

- [ ] **Step 4: Run; verify pass**

Run: `uv run pytest tests/shared/test_logging.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add mcp_servers/shared/logging.py tests/shared/test_logging.py
git commit -m "feat(shared): add scoped structured logger"
```

---

## Task 8: TWSE OpenAPI client (foundation for all TWSE-backed tools)

**Files:**
- Create: `mcp_servers/tw_market/__init__.py`
- Create: `mcp_servers/tw_market/twse_client.py`
- Test: `tests/tw_market/__init__.py`
- Test: `tests/tw_market/test_twse_client.py`
- Test: `tests/conftest.py`

- [ ] **Step 1: Create empty package files**

```python
# mcp_servers/tw_market/__init__.py
# (empty)
```

```python
# tests/tw_market/__init__.py
# (empty)
```

- [ ] **Step 2: Create root `tests/conftest.py` for VCR**

```python
# tests/conftest.py
import pytest


@pytest.fixture(scope="module")
def vcr_config():
    return {
        "filter_headers": ["authorization", "user-agent", "cookie"],
        "record_mode": "once",
        "cassette_library_dir": "tests/cassettes",
    }
```

- [ ] **Step 3: Write failing tests**

```python
# tests/tw_market/test_twse_client.py
import pytest

from mcp_servers.tw_market.twse_client import TwseClient


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_fetch_company_profile_returns_dict():
    async with TwseClient() as client:
        profile = await client.fetch_company_profile("2330")
    assert profile["公司代號"] == "2330"
    assert "公司名稱" in profile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_fetch_unknown_ticker_raises_not_found():
    from mcp_servers.shared.errors import NotFoundError

    async with TwseClient() as client:
        with pytest.raises(NotFoundError):
            await client.fetch_company_profile("9999")


@pytest.mark.asyncio
async def test_strip_tw_suffix():
    assert TwseClient._normalize_ticker("2330.TW") == "2330"
    assert TwseClient._normalize_ticker("2330") == "2330"
```

- [ ] **Step 4: Run; verify fail**

Run: `uv run pytest tests/tw_market/test_twse_client.py -v`
Expected: FAIL on import.

- [ ] **Step 5: Implement**

```python
# mcp_servers/tw_market/twse_client.py
"""TWSE OpenAPI client. Free, no key required.

Endpoints reference: https://openapi.twse.com.tw/
"""
from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

import httpx

from mcp_servers.shared.errors import DataSourceError, NotFoundError, RateLimitError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.logging import get_logger
from mcp_servers.shared.ratelimit import TokenBucket

log = get_logger("tw_market")
TWSE_BASE = "https://openapi.twse.com.tw/v1"


class TwseClient:
    """Async client for TWSE OpenAPI."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        self._bucket = TokenBucket(rate_per_second=3.0, capacity=3)

    async def __aenter__(self) -> "TwseClient":
        self._client = await self._stack.enter_async_context(build_client(scope="tw_market"))
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    @staticmethod
    def _normalize_ticker(ticker: str) -> str:
        """Strip `.TW` / `.TWO` suffix because TWSE OpenAPI uses bare 4-digit codes."""
        return ticker.upper().replace(".TW", "").replace(".TWO", "")

    async def _get(self, path: str) -> list[dict[str, Any]]:
        assert self._client is not None, "use TwseClient as async context manager"
        await self._bucket.acquire()
        url = f"{TWSE_BASE}/{path}"
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise DataSourceError(source="TWSE", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="TWSE")
        if r.status_code != 200:
            raise DataSourceError(source="TWSE", message=f"HTTP {r.status_code}")
        data = r.json()
        if not isinstance(data, list):
            raise DataSourceError(source="TWSE", message="unexpected payload (not a list)")
        return data

    async def fetch_company_profile(self, ticker: str) -> dict[str, Any]:
        bare = self._normalize_ticker(ticker)
        # opendata/t187ap03_L returns all listed companies; we filter locally and cache
        rows = await self._get("opendata/t187ap03_L")
        for row in rows:
            if row.get("公司代號") == bare:
                return row
        raise NotFoundError(resource="ticker", identifier=ticker)
```

- [ ] **Step 6: Record VCR cassettes (one-time, manual run)**

Run: `uv run pytest tests/tw_market/test_twse_client.py -v`

If cassettes don't exist yet (first run), VCR will record from real TWSE API. Expected: PASS, cassettes appear in `tests/cassettes/test_twse_client/`.

Then commit cassettes alongside the test.

- [ ] **Step 7: Commit**

```bash
git add mcp_servers/tw_market tests/tw_market tests/conftest.py tests/cassettes
git commit -m "feat(tw_market): add TwseClient with company profile fetch"
```

---

## Task 9: tw_market MCP server skeleton + first tool `get_company_profile`

**Files:**
- Create: `mcp_servers/tw_market/schemas.py`
- Create: `mcp_servers/tw_market/tools.py`
- Create: `mcp_servers/tw_market/server.py`
- Test: `tests/tw_market/test_tools_get_company_profile.py`
- Modify: `README.md` — add usage section

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_company_profile.py
import pytest

from mcp_servers.tw_market.tools import get_company_profile
from mcp_servers.tw_market.schemas import CompanyProfile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_company_profile_returns_typed():
    profile = await get_company_profile(ticker="2330.TW")
    assert isinstance(profile, CompanyProfile)
    assert profile.ticker == "2330.TW"
    assert profile.name_zh
    assert profile.industry
```

- [ ] **Step 2: Run; verify fail**

Run: `uv run pytest tests/tw_market/test_tools_get_company_profile.py -v`
Expected: FAIL on import.

- [ ] **Step 3: Implement schemas**

```python
# mcp_servers/tw_market/schemas.py
"""Pydantic I/O types for tw_market tools."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class CompanyProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name_zh: str
    name_en: str | None
    industry: str
    listing_date: str | None
    website: str | None
```

- [ ] **Step 4: Implement tool**

```python
# mcp_servers/tw_market/tools.py
"""MCP tool implementations for tw_market."""
from __future__ import annotations

from .schemas import CompanyProfile
from .twse_client import TwseClient


async def get_company_profile(ticker: str) -> CompanyProfile:
    """Fetch company profile (name, industry, listing date) for a TW listed company.

    Args:
        ticker: 4-digit TW ticker, optionally with `.TW`/`.TWO` suffix (e.g. "2330" or "2330.TW").
    """
    async with TwseClient() as client:
        row = await client.fetch_company_profile(ticker)
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return CompanyProfile(
        ticker=canonical.upper(),
        name_zh=row.get("公司名稱", ""),
        name_en=row.get("英文簡稱") or None,
        industry=row.get("產業別", ""),
        listing_date=row.get("上市日期") or None,
        website=row.get("公司網址") or None,
    )
```

- [ ] **Step 5: Implement server entrypoint**

```python
# mcp_servers/tw_market/server.py
"""TW market MCP server entrypoint.

Run as: `uv run mainstreet-tw` or `python -m mcp_servers.tw_market.server`
"""
from __future__ import annotations

import asyncio

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from . import tools as tw_tools

_SERVER = Server("mainstreet-tw")


@_SERVER.list_tools()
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
    ]


@_SERVER.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "get_company_profile":
        result = await tw_tools.get_company_profile(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    raise ValueError(f"unknown tool: {name}")


async def _run() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await _SERVER.run(read_stream, write_stream, _SERVER.create_initialization_options())


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Add `__main__.py`**

```python
# mcp_servers/tw_market/__main__.py
from .server import main

if __name__ == "__main__":
    main()
```

- [ ] **Step 7: Run tests; verify pass**

Run: `uv run pytest tests/tw_market/ -v`
Expected: PASS.

- [ ] **Step 8: Verify MCP server boots**

Run: `uv run mainstreet-tw < /dev/null` (will exit immediately on EOF — that's fine, we just want to confirm it starts).
Expected: no traceback.

- [ ] **Step 9: Commit**

```bash
git add mcp_servers/tw_market tests/tw_market
git commit -m "feat(tw_market): add MCP server skeleton + get_company_profile tool"
```

---

## Task 10: tw_market `get_monthly_revenue`

> **2026-04-26 caveat (post-impl):** TWSE OpenAPI's `opendata/t187ap05_L`
> dataset returns only the **most recent month per company**, not a series.
> The `n` parameter is therefore forward-compatible (caps the slice) but does
> not actually return N months of history. A FinMind-backed v1.5 layer is
> planned to fix this.

**Files:**
- Modify: `mcp_servers/tw_market/twse_client.py` — add `fetch_monthly_revenue`
- Modify: `mcp_servers/tw_market/schemas.py` — add `MonthlyRevenuePoint`, `MonthlyRevenue`
- Modify: `mcp_servers/tw_market/tools.py` — add `get_monthly_revenue`
- Modify: `mcp_servers/tw_market/server.py` — register tool
- Test: `tests/tw_market/test_tools_get_monthly_revenue.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_monthly_revenue.py
import pytest

from mcp_servers.tw_market.tools import get_monthly_revenue
from mcp_servers.tw_market.schemas import MonthlyRevenue


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_monthly_revenue_returns_n_points():
    rev = await get_monthly_revenue(ticker="2330.TW", n=24)
    assert isinstance(rev, MonthlyRevenue)
    assert rev.ticker == "2330.TW"
    assert 1 <= len(rev.points) <= 24
    assert rev.points[0].yoy_pct is not None
```

- [ ] **Step 2: Add schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
from datetime import date


class MonthlyRevenuePoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    month: int
    revenue_twd: int
    yoy_pct: float | None
    mom_pct: float | None


class MonthlyRevenue(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    points: list[MonthlyRevenuePoint]
```

- [ ] **Step 3: Add client method**

```python
# Append to mcp_servers/tw_market/twse_client.py inside class TwseClient
    async def fetch_monthly_revenue(self, ticker: str, n: int = 24) -> list[dict[str, Any]]:
        """TWSE 月營收 (opendata/t187ap05_L). Returns most recent up to n months."""
        bare = self._normalize_ticker(ticker)
        rows = await self._get("opendata/t187ap05_L")
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="monthly_revenue", identifier=ticker)
        # TWSE returns newest month first; trim
        return filtered[:n]
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import MonthlyRevenue, MonthlyRevenuePoint


async def get_monthly_revenue(ticker: str, n: int = 24) -> MonthlyRevenue:
    """Fetch up to n recent monthly revenues for a TW listed company.

    Each point includes raw revenue (TWD), YoY %, and MoM %.
    """
    async with TwseClient() as client:
        rows = await client.fetch_monthly_revenue(ticker, n=n)
    points = [
        MonthlyRevenuePoint(
            year=int(r["資料年月"][:4]),
            month=int(r["資料年月"][4:6]),
            revenue_twd=int(r["當月營收"].replace(",", "")),
            yoy_pct=_pct(r.get("去年同月增減(%)")),
            mom_pct=_pct(r.get("上月比較增減(%)")),
        )
        for r in rows
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return MonthlyRevenue(ticker=canonical.upper(), points=points)


def _pct(raw: str | None) -> float | None:
    if raw in (None, "", "-"):
        return None
    try:
        return float(str(raw).replace(",", ""))
    except (ValueError, TypeError):
        return None
```

- [ ] **Step 5: Register in server**

```python
# Modify mcp_servers/tw_market/server.py list_tools(): append a new Tool entry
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
```

```python
# In call_tool, add another branch
    if name == "get_monthly_revenue":
        result = await tw_tools.get_monthly_revenue(
            ticker=arguments["ticker"], n=arguments.get("n", 24)
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run tests + record cassette + commit**

Run: `uv run pytest tests/tw_market/test_tools_get_monthly_revenue.py -v`
Expected: PASS.

```bash
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_monthly_revenue tool"
```

---

## Task 11: tw_market `get_financial_statements`

> **2026-04-26 caveat (post-impl):** TWSE OpenAPI's `opendata/t187ap06_L_ci`
> (income) and `opendata/t187ap07_L_ci` (balance) datasets return only the
> **most recent quarter per company**, not a series. The `n` parameter is
> forward-compat. **No cashflow dataset exists** in TWSE OpenAPI (verified by
> enumerating all 143 swagger paths) — `get_financial_statements("cashflow")`
> raises a clear `DataSourceError`. FinMind v1.5 will provide full historical
> series including cashflow.

**Files:**
- Modify: `mcp_servers/tw_market/twse_client.py` — add `fetch_financial_statements`
- Modify: `mcp_servers/tw_market/schemas.py` — add types
- Modify: `mcp_servers/tw_market/tools.py` — add tool
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_financial_statements.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_financial_statements.py
import pytest

from mcp_servers.tw_market.tools import get_financial_statements
from mcp_servers.tw_market.schemas import FinancialStatements


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_financials_income_statement():
    stmt = await get_financial_statements(ticker="2330.TW", statement_type="income", n=4)
    assert isinstance(stmt, FinancialStatements)
    assert stmt.statement_type == "income"
    assert len(stmt.periods) >= 1
    period = stmt.periods[0]
    assert period.year >= 2020
    assert period.line_items
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
from typing import Literal

StatementType = Literal["income", "balance", "cashflow"]


class FinancialPeriodData(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    quarter: int
    line_items: dict[str, int]  # zh-TW key → TWD


class FinancialStatements(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    statement_type: StatementType
    periods: list[FinancialPeriodData]
```

- [ ] **Step 3: Add client method**

```python
# Append to mcp_servers/tw_market/twse_client.py
    _STATEMENT_DATASETS: dict[str, str] = {
        # TWSE OpenAPI codes (verified manually before implementing this task):
        # https://openapi.twse.com.tw/  → search 綜合損益表 / 資產負債表 / 現金流量表
        "income": "opendata/t187ap06_L_ci",
        "balance": "opendata/t187ap07_L",
        "cashflow": "opendata/t187ap07_L_cs",
    }

    async def fetch_financial_statements(
        self, ticker: str, statement_type: str, n: int = 8
    ) -> list[dict[str, Any]]:
        path = self._STATEMENT_DATASETS.get(statement_type)
        if not path:
            raise ValueError(f"unknown statement_type: {statement_type}")
        bare = self._normalize_ticker(ticker)
        rows = await self._get(path)
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="financial_statement", identifier=ticker)
        return filtered[:n]
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import FinancialPeriodData, FinancialStatements, StatementType


async def get_financial_statements(
    ticker: str, statement_type: StatementType, n: int = 8
) -> FinancialStatements:
    """Fetch quarterly financial statements (income / balance / cashflow) for a TW company.

    Args:
        ticker: TW ticker.
        statement_type: 'income' | 'balance' | 'cashflow'.
        n: most recent N periods to return.
    """
    async with TwseClient() as client:
        rows = await client.fetch_financial_statements(ticker, statement_type, n=n)
    periods = [
        FinancialPeriodData(
            year=int(r["年度"]),
            quarter=int(r["季別"]) if r.get("季別") else 4,
            line_items={
                k: int(str(v).replace(",", ""))
                for k, v in r.items()
                if k not in {"出表日期", "公司代號", "公司名稱", "年度", "季別"}
                and v not in (None, "")
                and str(v).replace(",", "").replace("-", "").isdigit()
            },
        )
        for r in rows
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return FinancialStatements(
        ticker=canonical.upper(), statement_type=statement_type, periods=periods
    )
```

- [ ] **Step 5: Register in server**

```python
# Append in mcp_servers/tw_market/server.py list_tools()
        Tool(
            name="get_financial_statements",
            description="Fetch quarterly income/balance/cashflow statements for a TW company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "statement_type": {"type": "string", "enum": ["income", "balance", "cashflow"]},
                    "n": {"type": "integer", "default": 8, "minimum": 1, "maximum": 20},
                },
                "required": ["ticker", "statement_type"],
            },
        ),
```

```python
# In call_tool
    if name == "get_financial_statements":
        result = await tw_tools.get_financial_statements(
            ticker=arguments["ticker"],
            statement_type=arguments["statement_type"],
            n=arguments.get("n", 8),
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

Run: `uv run pytest tests/tw_market/test_tools_get_financial_statements.py -v`
Expected: PASS.

```bash
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_financial_statements tool"
```

---

## Task 12: tw_market `get_dividend_history`

> **2026-04-26 caveat (post-impl):** TWSE OpenAPI's `opendata/t187ap45_L`
> dataset returns only the **most recent dividend resolution per company**,
> not a series. The `years` parameter is forward-compat. The ex-date is
> approximated from the board-resolution date since TWSE OpenAPI does not
> publish payment / ex dates separately. FinMind v1.5 will provide full
> dividend history.

**Files:**
- Modify: `mcp_servers/tw_market/twse_client.py` — add `fetch_dividend_history`
- Modify: `mcp_servers/tw_market/schemas.py` — add `DividendEvent`, `DividendHistory`
- Modify: `mcp_servers/tw_market/tools.py` — add `get_dividend_history`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_dividend_history.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_dividend_history.py
import pytest

from mcp_servers.tw_market.tools import get_dividend_history
from mcp_servers.tw_market.schemas import DividendHistory


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_dividend_history():
    h = await get_dividend_history(ticker="2330.TW", years=10)
    assert isinstance(h, DividendHistory)
    assert h.ticker == "2330.TW"
    assert len(h.events) >= 1
    e = h.events[0]
    assert e.year >= 2014
    assert e.cash_dividend_per_share is not None
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class DividendEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    year: int
    cash_dividend_per_share: float | None
    stock_dividend_per_share: float | None
    ex_dividend_date: str | None


class DividendHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    events: list[DividendEvent]
```

- [ ] **Step 3: Add client method**

```python
# Append to mcp_servers/tw_market/twse_client.py
    async def fetch_dividend_history(self, ticker: str, years: int = 10) -> list[dict[str, Any]]:
        """TWSE 股利分派 opendata/t187ap37_L."""
        bare = self._normalize_ticker(ticker)
        rows = await self._get("opendata/t187ap37_L")
        filtered = [r for r in rows if r.get("公司代號") == bare]
        if not filtered:
            raise NotFoundError(resource="dividend_history", identifier=ticker)
        return filtered[:years]
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import DividendEvent, DividendHistory


async def get_dividend_history(ticker: str, years: int = 10) -> DividendHistory:
    """Fetch up to N years of dividend history (cash + stock) for a TW company."""
    async with TwseClient() as client:
        rows = await client.fetch_dividend_history(ticker, years=years)
    events = [
        DividendEvent(
            year=int(r.get("股利所屬年度") or r.get("年度") or 0),
            cash_dividend_per_share=_float_or_none(r.get("現金股利")),
            stock_dividend_per_share=_float_or_none(r.get("股票股利")),
            ex_dividend_date=r.get("除息交易日") or None,
        )
        for r in rows
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return DividendHistory(ticker=canonical.upper(), events=events)


def _float_or_none(raw: object) -> float | None:
    if raw in (None, "", "-"):
        return None
    try:
        return float(str(raw).replace(",", ""))
    except (ValueError, TypeError):
        return None
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="get_dividend_history",
            description="Fetch up to N years of cash + stock dividend history for a TW company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "years": {"type": "integer", "default": 10, "minimum": 1, "maximum": 30},
                },
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_dividend_history":
        result = await tw_tools.get_dividend_history(
            ticker=arguments["ticker"], years=arguments.get("years", 10)
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_get_dividend_history.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_dividend_history tool"
```

---

## Task 13: tw_market `get_price_history` (yfinance)

**Files:**
- Create: `mcp_servers/tw_market/yfinance_client.py`
- Modify: `mcp_servers/tw_market/schemas.py` — `PriceBar`, `PriceHistory`
- Modify: `mcp_servers/tw_market/tools.py` — `get_price_history`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_price_history.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_price_history.py
import pytest

from mcp_servers.tw_market.tools import get_price_history
from mcp_servers.tw_market.schemas import PriceHistory


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_price_history_default_period():
    h = await get_price_history(ticker="2330.TW", period="3mo")
    assert isinstance(h, PriceHistory)
    assert h.ticker == "2330.TW"
    assert len(h.bars) > 30
    bar = h.bars[0]
    assert bar.open > 0
    assert bar.close > 0
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class PriceBar(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    open: float
    high: float
    low: float
    close: float
    volume: int


class PriceHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: str
    bars: list[PriceBar]
```

- [ ] **Step 3: Implement yfinance client**

```python
# mcp_servers/tw_market/yfinance_client.py
"""yfinance wrapper for TW tickers. yfinance is sync; we run it in a threadpool."""
from __future__ import annotations

import asyncio
from typing import Any

import yfinance as yf

from mcp_servers.shared.errors import DataSourceError, NotFoundError


async def fetch_price_history(ticker: str, period: str = "3mo") -> list[dict[str, Any]]:
    """Run yfinance.Ticker(...).history() in a thread; return list of bar dicts."""

    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.history(period=period, auto_adjust=False)
        if df.empty:
            raise NotFoundError(resource="price_history", identifier=ticker)
        bars = []
        for idx, row in df.iterrows():
            bars.append({
                "date": idx.strftime("%Y-%m-%d"),
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": int(row["Volume"]),
            })
        return bars

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import PriceBar, PriceHistory
from .yfinance_client import fetch_price_history as _yf_history


async def get_price_history(ticker: str, period: str = "3mo") -> PriceHistory:
    """Fetch OHLCV daily bars for a TW ticker via yfinance.

    Args:
        ticker: TW ticker, must include `.TW`/`.TWO` suffix for yfinance.
        period: yfinance period string (1d/5d/1mo/3mo/6mo/1y/2y/5y/10y/max).
    """
    bars_raw = await _yf_history(ticker, period=period)
    bars = [PriceBar(**b) for b in bars_raw]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return PriceHistory(ticker=canonical.upper(), period=period, bars=bars)
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="get_price_history",
            description="Fetch daily OHLCV bars for a TW ticker via yfinance.",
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
```

```python
# In call_tool
    if name == "get_price_history":
        result = await tw_tools.get_price_history(
            ticker=arguments["ticker"], period=arguments.get("period", "3mo")
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_get_price_history.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_price_history via yfinance"
```

---

## Task 14: tw_market `get_etf_holdings`

> **2026-04-26 caveat (post-impl):** TWSE OpenAPI does **not** expose ETF
> constituents at all (only fund metadata in `opendata/t187ap47_L` and ETF
> dollar-cost-average ranks in `ETFReport/ETFRank`). We fall back to
> yfinance's `funds_data.top_holdings`, which Yahoo limits to ~10 positions
> (0050 has ~50 in reality). For full transparency, scrape the issuer's
> published holdings file (e.g. yuantaetfs.com) — out of scope for v0.1.0.

**Files:**
- Modify: `mcp_servers/tw_market/twse_client.py` — `fetch_etf_holdings`
- Modify: `mcp_servers/tw_market/schemas.py` — `EtfHolding`, `EtfHoldings`
- Modify: `mcp_servers/tw_market/tools.py` — `get_etf_holdings`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_etf_holdings.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_etf_holdings.py
import pytest

from mcp_servers.tw_market.tools import get_etf_holdings
from mcp_servers.tw_market.schemas import EtfHoldings


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_etf_holdings_0050():
    h = await get_etf_holdings(ticker="0050.TW")
    assert isinstance(h, EtfHoldings)
    assert h.ticker == "0050.TW"
    assert len(h.holdings) >= 30
    top = h.holdings[0]
    assert top.weight_pct > 0
    assert top.holding_ticker
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class EtfHolding(BaseModel):
    model_config = ConfigDict(frozen=True)

    holding_ticker: str
    name: str
    weight_pct: float


class EtfHoldings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    as_of: str | None
    holdings: list[EtfHolding]
```

- [ ] **Step 3: Add client method**

```python
# Append to mcp_servers/tw_market/twse_client.py
    async def fetch_etf_holdings(self, ticker: str) -> list[dict[str, Any]]:
        """TWSE ETF holdings opendata/etfholdings."""
        bare = self._normalize_ticker(ticker)
        rows = await self._get("opendata/etfholdings")
        filtered = [r for r in rows if r.get("ETF代號") == bare]
        if not filtered:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        return filtered
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import EtfHolding, EtfHoldings


async def get_etf_holdings(ticker: str) -> EtfHoldings:
    """Fetch full holdings list of a TW-listed ETF (e.g. 0050, 006208)."""
    async with TwseClient() as client:
        rows = await client.fetch_etf_holdings(ticker)
    holdings = [
        EtfHolding(
            holding_ticker=str(r.get("成分股代號", "")).strip(),
            name=str(r.get("成分股名稱", "")).strip(),
            weight_pct=_float_or_none(r.get("持股比例(%)")) or 0.0,
        )
        for r in rows
    ]
    holdings.sort(key=lambda h: h.weight_pct, reverse=True)
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    as_of = rows[0].get("資料日期") if rows else None
    return EtfHoldings(ticker=canonical.upper(), as_of=as_of, holdings=holdings)
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="get_etf_holdings",
            description="Fetch full holdings list of a TW-listed ETF (e.g. 0050, 006208).",
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_etf_holdings":
        result = await tw_tools.get_etf_holdings(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_get_etf_holdings.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_etf_holdings tool"
```

---

## Task 15: tw_market `get_material_announcements` (MOPS)

> **2026-04-26 caveat (post-impl):** The plan assumed legacy MOPS form-post
> endpoints at `/mops/web/ajax_*`; those are firewalled. The actual
> implementation uses MOPS's modern Vue SPA + JSON API:
> - Base: `POST https://mops.twse.com.tw/mops/api/<endpoint>`
> - Content-Type: `application/json`
> - For `s=="base"` actions (e.g. `t05st01` for material announcements):
>   raw params as JSON object.
> - Response: `{"code":200, "result":{...}}`; non-200 typically means no data.
> - ROC year conversion: `roc_year = ad_year - 1911`.
>
> Verified working against live MOPS as of 2026-04 (returned 126 real items
> for 2330 in a 180-day window).

**Files:**
- Create: `mcp_servers/tw_market/mops_client.py`
- Modify: `mcp_servers/tw_market/schemas.py` — `Announcement`, `Announcements`
- Modify: `mcp_servers/tw_market/tools.py` — `get_material_announcements`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_material_announcements.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_material_announcements.py
import pytest
from datetime import date, timedelta

from mcp_servers.tw_market.tools import get_material_announcements
from mcp_servers.tw_market.schemas import Announcements


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_material_announcements_2330():
    since = (date.today() - timedelta(days=180)).isoformat()
    a = await get_material_announcements(ticker="2330.TW", since=since)
    assert isinstance(a, Announcements)
    assert a.ticker == "2330.TW"
    assert isinstance(a.items, list)
    if a.items:
        item = a.items[0]
        assert item.date
        assert item.subject
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class Announcement(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    time: str | None
    subject: str
    url: str | None


class Announcements(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    since: str
    items: list[Announcement]
```

- [ ] **Step 3: Implement MOPS client**

```python
# mcp_servers/tw_market/mops_client.py
"""MOPS (公開資訊觀測站) scraper. HTML POST form, no API key.

Endpoint: https://mops.twse.com.tw/mops/web/ajax_t05st02 (重大訊息)
"""
from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

import httpx
from bs4 import BeautifulSoup

from mcp_servers.shared.errors import DataSourceError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.ratelimit import TokenBucket


class MopsClient:
    BASE = "https://mops.twse.com.tw/mops"

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        self._bucket = TokenBucket(rate_per_second=2.0, capacity=2)

    async def __aenter__(self) -> "MopsClient":
        self._client = await self._stack.enter_async_context(build_client(scope="tw_market_mops"))
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    @staticmethod
    def _bare(ticker: str) -> str:
        return ticker.upper().replace(".TW", "").replace(".TWO", "")

    async def fetch_material_announcements(self, ticker: str, since_yyyy_mm_dd: str) -> list[dict[str, str]]:
        """Fetch material announcements (重大訊息) since a date.

        Returns list of {date, time, subject, url}.
        """
        assert self._client is not None
        await self._bucket.acquire()
        bare = self._bare(ticker)
        # MOPS expects ROC year (year - 1911)
        y, m, d = since_yyyy_mm_dd.split("-")
        roc_year = int(y) - 1911
        form = {
            "encodeURIComponent": "1",
            "step": "1",
            "co_id": bare,
            "year": str(roc_year),
            "month": m,
            "day": d,
        }
        url = f"{self.BASE}/web/ajax_t05st01"
        try:
            r = await self._client.post(url, data=form)
        except httpx.HTTPError as e:
            raise DataSourceError(source="MOPS", message=f"network error: {e}") from e
        if r.status_code != 200:
            raise DataSourceError(source="MOPS", message=f"HTTP {r.status_code}")
        return self._parse_announcements_table(r.text)

    @staticmethod
    def _parse_announcements_table(html: str) -> list[dict[str, str]]:
        soup = BeautifulSoup(html, "html.parser")
        items: list[dict[str, str]] = []
        for tr in soup.select("table tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(cells) < 4:
                continue
            roc_date = cells[0]
            time_str = cells[1] if len(cells) > 1 else ""
            subject = cells[2] if len(cells) > 2 else ""
            link_tag = tr.find("a")
            href = link_tag["href"] if link_tag and link_tag.has_attr("href") else None
            try:
                roc_y, mm, dd = roc_date.split("/")
                iso_date = f"{int(roc_y) + 1911:04d}-{int(mm):02d}-{int(dd):02d}"
            except ValueError:
                continue
            items.append({"date": iso_date, "time": time_str, "subject": subject, "url": href or ""})
        return items
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .mops_client import MopsClient
from .schemas import Announcement, Announcements


async def get_material_announcements(ticker: str, since: str) -> Announcements:
    """Fetch MOPS material announcements (重大訊息) for a TW company since `since`.

    Args:
        ticker: TW ticker.
        since: ISO date string YYYY-MM-DD.
    """
    async with MopsClient() as client:
        rows = await client.fetch_material_announcements(ticker, since_yyyy_mm_dd=since)
    items = [
        Announcement(
            date=r["date"],
            time=r.get("time") or None,
            subject=r["subject"],
            url=r.get("url") or None,
        )
        for r in rows
        if r["date"] >= since
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return Announcements(ticker=canonical.upper(), since=since, items=items)
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="get_material_announcements",
            description="Fetch MOPS material announcements (重大訊息) for a TW company since a date.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "since": {"type": "string", "description": "ISO date YYYY-MM-DD"},
                },
                "required": ["ticker", "since"],
            },
        ),
```

```python
# In call_tool
    if name == "get_material_announcements":
        result = await tw_tools.get_material_announcements(
            ticker=arguments["ticker"], since=arguments["since"]
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_get_material_announcements.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_material_announcements via MOPS"
```

---

## Task 16: tw_market `get_earnings_call_materials` (MOPS 法說會)

> **2026-04-26 caveat (post-impl):** Like Task 15, this uses MOPS's modern
> JSON API. The `t100sb02_1` action is invoked via the `redirectToOld`
> envelope (`{"apiName": "...", "parameters": {...}}`). The response carries
> an encrypted `redirectUrl` to legacy `mopsov.twse.com.tw`; PDFs are GETtable
> at `/server-java/FileDownLoad?...`. Verified against live MOPS as of 2026-04
> (returned 16 real items for 2330/2025).

**Files:**
- Modify: `mcp_servers/tw_market/mops_client.py` — `fetch_earnings_call_materials`
- Modify: `mcp_servers/tw_market/schemas.py` — `EarningsCallMaterial`, `EarningsCallMaterials`
- Modify: `mcp_servers/tw_market/tools.py` — `get_earnings_call_materials`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_get_earnings_call_materials.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_get_earnings_call_materials.py
import pytest

from mcp_servers.tw_market.tools import get_earnings_call_materials
from mcp_servers.tw_market.schemas import EarningsCallMaterials


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_earnings_call_materials_2330():
    m = await get_earnings_call_materials(ticker="2330.TW", year=2025)
    assert isinstance(m, EarningsCallMaterials)
    assert m.ticker == "2330.TW"
    # 2330 holds quarterly earnings calls; expect ≥ 1 in 2025
    assert isinstance(m.materials, list)
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class EarningsCallMaterial(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    title: str
    pdf_url: str | None
    quarter: int | None


class EarningsCallMaterials(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    year: int
    materials: list[EarningsCallMaterial]
```

- [ ] **Step 3: Add MOPS method**

```python
# Append to mcp_servers/tw_market/mops_client.py inside class MopsClient
    async def fetch_earnings_call_materials(self, ticker: str, year: int) -> list[dict[str, str]]:
        """法說會資料 from t100sb02_1.

        Endpoint: https://mops.twse.com.tw/mops/web/ajax_t100sb02_1
        """
        assert self._client is not None
        await self._bucket.acquire()
        bare = self._bare(ticker)
        roc_year = year - 1911
        form = {
            "encodeURIComponent": "1",
            "step": "1",
            "TYPEK": "all",
            "co_id": bare,
            "year": str(roc_year),
        }
        url = f"{self.BASE}/web/ajax_t100sb02_1"
        try:
            r = await self._client.post(url, data=form)
        except httpx.HTTPError as e:
            raise DataSourceError(source="MOPS", message=f"network error: {e}") from e
        if r.status_code != 200:
            raise DataSourceError(source="MOPS", message=f"HTTP {r.status_code}")
        return self._parse_earnings_calls(r.text)

    @staticmethod
    def _parse_earnings_calls(html: str) -> list[dict[str, str]]:
        soup = BeautifulSoup(html, "html.parser")
        items: list[dict[str, str]] = []
        for tr in soup.select("table tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(cells) < 4:
                continue
            roc_date = cells[0]
            title = cells[2] if len(cells) > 2 else ""
            link_tag = tr.find("a")
            pdf = link_tag["href"] if link_tag and link_tag.has_attr("href") else None
            try:
                roc_y, mm, dd = roc_date.split("/")
                iso = f"{int(roc_y) + 1911:04d}-{int(mm):02d}-{int(dd):02d}"
            except ValueError:
                continue
            quarter = None
            for q in (1, 2, 3, 4):
                if f"Q{q}" in title or f"第{q}季" in title or f"第{['一','二','三','四'][q-1]}季" in title:
                    quarter = q
                    break
            items.append({"date": iso, "title": title, "pdf_url": pdf or "", "quarter": str(quarter or "")})
        return items
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import EarningsCallMaterial, EarningsCallMaterials


async def get_earnings_call_materials(ticker: str, year: int) -> EarningsCallMaterials:
    """Fetch MOPS earnings call (法說會) materials for a TW company in a given year."""
    async with MopsClient() as client:
        rows = await client.fetch_earnings_call_materials(ticker, year=year)
    materials = [
        EarningsCallMaterial(
            date=r["date"],
            title=r["title"],
            pdf_url=r.get("pdf_url") or None,
            quarter=int(r["quarter"]) if r.get("quarter") else None,
        )
        for r in rows
    ]
    canonical = ticker if "." in ticker else f"{ticker}.TW"
    return EarningsCallMaterials(ticker=canonical.upper(), year=year, materials=materials)
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="get_earnings_call_materials",
            description="Fetch MOPS earnings call (法說會) PDFs and meeting records for a TW company in a year.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "year": {"type": "integer", "minimum": 2010, "maximum": 2100},
                },
                "required": ["ticker", "year"],
            },
        ),
```

```python
# In call_tool
    if name == "get_earnings_call_materials":
        result = await tw_tools.get_earnings_call_materials(
            ticker=arguments["ticker"], year=arguments["year"]
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_get_earnings_call_materials.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add get_earnings_call_materials via MOPS"
```

---

## Task 17: tw_market `screen_by_fundamentals` (local cache filter)

**Files:**
- Modify: `mcp_servers/tw_market/twse_client.py` — `fetch_screener_universe`
- Modify: `mcp_servers/tw_market/schemas.py` — `ScreenerHit`, `ScreenerResult`
- Modify: `mcp_servers/tw_market/tools.py` — `screen_by_fundamentals`
- Modify: `mcp_servers/tw_market/server.py` — register
- Test: `tests/tw_market/test_tools_screen_by_fundamentals.py`

- [ ] **Step 1: Write failing test**

```python
# tests/tw_market/test_tools_screen_by_fundamentals.py
import pytest

from mcp_servers.tw_market.tools import screen_by_fundamentals
from mcp_servers.tw_market.schemas import ScreenerResult


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_screen_min_yoy_revenue():
    res = await screen_by_fundamentals(min_latest_monthly_yoy_pct=20.0, limit=10)
    assert isinstance(res, ScreenerResult)
    assert len(res.hits) <= 10
    for h in res.hits:
        assert h.latest_yoy_pct is not None
        assert h.latest_yoy_pct >= 20.0
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/tw_market/schemas.py
class ScreenerHit(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name: str
    industry: str | None
    latest_yoy_pct: float | None
    latest_revenue_twd: int | None


class ScreenerResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    filters_applied: dict[str, float | str | int]
    hits: list[ScreenerHit]
```

- [ ] **Step 3: Add helper to TwseClient**

```python
# Append to mcp_servers/tw_market/twse_client.py
    async def fetch_screener_universe(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Fetch (companies, latest_monthly_revenues) for the screener."""
        companies = await self._get("opendata/t187ap03_L")
        revenues = await self._get("opendata/t187ap05_L")
        return companies, revenues
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/tw_market/tools.py
from .schemas import ScreenerHit, ScreenerResult


async def screen_by_fundamentals(
    min_latest_monthly_yoy_pct: float | None = None,
    industry_contains: str | None = None,
    limit: int = 50,
) -> ScreenerResult:
    """Screen TW listed companies by fundamental filters using cached TWSE data.

    Args:
        min_latest_monthly_yoy_pct: keep only companies whose latest monthly revenue YoY ≥ this %.
        industry_contains: substring match (case-insensitive) on the industry field.
        limit: cap on number of hits returned.
    """
    async with TwseClient() as client:
        companies, revenues = await client.fetch_screener_universe()
    # index latest revenue per ticker
    latest_rev: dict[str, dict[str, Any]] = {}
    for r in revenues:
        code = r.get("公司代號")
        if not code:
            continue
        # rows are newest-first; first occurrence is latest
        if code not in latest_rev:
            latest_rev[code] = r
    hits: list[ScreenerHit] = []
    for c in companies:
        code = c.get("公司代號")
        if not code:
            continue
        rev = latest_rev.get(code)
        yoy = _pct(rev.get("去年同月增減(%)")) if rev else None
        revenue = (
            int(rev["當月營收"].replace(",", ""))
            if rev and rev.get("當月營收") and str(rev["當月營收"]).replace(",", "").isdigit()
            else None
        )
        if min_latest_monthly_yoy_pct is not None and (yoy is None or yoy < min_latest_monthly_yoy_pct):
            continue
        industry = c.get("產業別") or ""
        if industry_contains and industry_contains.lower() not in industry.lower():
            continue
        hits.append(
            ScreenerHit(
                ticker=f"{code}.TW",
                name=c.get("公司名稱", ""),
                industry=industry or None,
                latest_yoy_pct=yoy,
                latest_revenue_twd=revenue,
            )
        )
    hits.sort(key=lambda h: (h.latest_yoy_pct or -9999), reverse=True)
    filters: dict[str, float | str | int] = {"limit": limit}
    if min_latest_monthly_yoy_pct is not None:
        filters["min_latest_monthly_yoy_pct"] = min_latest_monthly_yoy_pct
    if industry_contains:
        filters["industry_contains"] = industry_contains
    return ScreenerResult(filters_applied=filters, hits=hits[:limit])
```

- [ ] **Step 5: Register in server**

```python
# Append in list_tools()
        Tool(
            name="screen_by_fundamentals",
            description="Screen TW listed companies by basic fundamental filters (latest monthly YoY, industry).",
            inputSchema={
                "type": "object",
                "properties": {
                    "min_latest_monthly_yoy_pct": {"type": "number"},
                    "industry_contains": {"type": "string"},
                    "limit": {"type": "integer", "default": 50, "minimum": 1, "maximum": 500},
                },
            },
        ),
```

```python
# In call_tool
    if name == "screen_by_fundamentals":
        result = await tw_tools.screen_by_fundamentals(
            min_latest_monthly_yoy_pct=arguments.get("min_latest_monthly_yoy_pct"),
            industry_contains=arguments.get("industry_contains"),
            limit=arguments.get("limit", 50),
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/tw_market/test_tools_screen_by_fundamentals.py -v
git add mcp_servers/tw_market tests/tw_market tests/cassettes
git commit -m "feat(tw_market): add screen_by_fundamentals tool"
```

---

## Task 18: us_market — EDGAR client + MCP skeleton + `get_company_profile`

**Files:**
- Create: `mcp_servers/us_market/__init__.py`
- Create: `mcp_servers/us_market/schemas.py`
- Create: `mcp_servers/us_market/edgar_client.py`
- Create: `mcp_servers/us_market/yfinance_client.py`
- Create: `mcp_servers/us_market/tools.py`
- Create: `mcp_servers/us_market/server.py`
- Create: `mcp_servers/us_market/__main__.py`
- Test: `tests/us_market/__init__.py`
- Test: `tests/us_market/test_edgar_client.py`
- Test: `tests/us_market/test_tools_get_company_profile.py`

- [ ] **Step 1: Empty package files**

```python
# mcp_servers/us_market/__init__.py
# (empty)

# tests/us_market/__init__.py
# (empty)
```

- [ ] **Step 2: Write failing tests**

```python
# tests/us_market/test_edgar_client.py
import pytest

from mcp_servers.us_market.edgar_client import EdgarClient
from mcp_servers.shared.errors import NotFoundError


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_resolve_cik_for_aapl():
    async with EdgarClient() as c:
        cik = await c.resolve_cik("AAPL")
    assert cik == "0000320193"


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_resolve_cik_for_unknown_raises():
    async with EdgarClient() as c:
        with pytest.raises(NotFoundError):
            await c.resolve_cik("ZZZZQQQQ")
```

```python
# tests/us_market/test_tools_get_company_profile.py
import pytest

from mcp_servers.us_market.tools import get_company_profile
from mcp_servers.us_market.schemas import UsCompanyProfile


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_company_profile_aapl():
    p = await get_company_profile(ticker="AAPL")
    assert isinstance(p, UsCompanyProfile)
    assert p.ticker == "AAPL"
    assert p.name
    assert p.cik == "0000320193"
```

- [ ] **Step 3: Schemas**

```python
# mcp_servers/us_market/schemas.py
"""Pydantic types for us_market tools."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class UsCompanyProfile(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    name: str
    cik: str
    sector: str | None
    industry: str | None
    website: str | None
    summary: str | None
```

- [ ] **Step 4: EDGAR client**

```python
# mcp_servers/us_market/edgar_client.py
"""SEC EDGAR client. Free; requires User-Agent.

Docs: https://www.sec.gov/edgar/sec-api-documentation
"""
from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

import httpx

from mcp_servers.shared.errors import DataSourceError, NotFoundError, RateLimitError
from mcp_servers.shared.http import build_client
from mcp_servers.shared.logging import get_logger
from mcp_servers.shared.ratelimit import TokenBucket

log = get_logger("us_market")
EDGAR_BASE = "https://data.sec.gov"
EDGAR_WWW = "https://www.sec.gov"


class EdgarClient:
    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._client: httpx.AsyncClient | None = None
        # SEC asks ≤10 req/s sustained; we stay under.
        self._bucket = TokenBucket(rate_per_second=8.0, capacity=8)
        self._ticker_to_cik: dict[str, str] | None = None

    async def __aenter__(self) -> "EdgarClient":
        self._client = await self._stack.enter_async_context(build_client(scope="us_market"))
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._stack.aclose()

    async def _get_json(self, url: str) -> Any:
        assert self._client is not None
        await self._bucket.acquire()
        try:
            r = await self._client.get(url)
        except httpx.HTTPError as e:
            raise DataSourceError(source="EDGAR", message=f"network error: {e}") from e
        if r.status_code == 429:
            raise RateLimitError(source="EDGAR")
        if r.status_code == 404:
            raise NotFoundError(resource="edgar_url", identifier=url)
        if r.status_code != 200:
            raise DataSourceError(source="EDGAR", message=f"HTTP {r.status_code}")
        return r.json()

    async def _load_ticker_index(self) -> dict[str, str]:
        if self._ticker_to_cik is None:
            data = await self._get_json(f"{EDGAR_WWW}/files/company_tickers.json")
            self._ticker_to_cik = {
                row["ticker"].upper(): f"{int(row['cik_str']):010d}" for row in data.values()
            }
        return self._ticker_to_cik

    async def resolve_cik(self, ticker: str) -> str:
        idx = await self._load_ticker_index()
        cik = idx.get(ticker.upper())
        if not cik:
            raise NotFoundError(resource="ticker", identifier=ticker)
        return cik

    async def fetch_submissions(self, ticker: str) -> dict[str, Any]:
        cik = await self.resolve_cik(ticker)
        return await self._get_json(f"{EDGAR_BASE}/submissions/CIK{cik}.json")
```

- [ ] **Step 5: Tools — `get_company_profile`**

```python
# mcp_servers/us_market/tools.py
"""MCP tool implementations for us_market."""
from __future__ import annotations

from .edgar_client import EdgarClient
from .schemas import UsCompanyProfile


async def get_company_profile(ticker: str) -> UsCompanyProfile:
    """Fetch company profile (name, CIK, sector, industry) for a US listed company.

    Sources: SEC EDGAR submissions endpoint.
    """
    async with EdgarClient() as client:
        sub = await client.fetch_submissions(ticker)
    return UsCompanyProfile(
        ticker=ticker.upper(),
        name=sub.get("name", ""),
        cik=f"{int(sub.get('cik', 0)):010d}",
        sector=sub.get("sicDescription") or None,
        industry=None,
        website=sub.get("website") or None,
        summary=sub.get("description") or None,
    )
```

- [ ] **Step 6: yfinance client + server skeleton**

```python
# mcp_servers/us_market/yfinance_client.py
"""yfinance wrapper for US tickers."""
from __future__ import annotations

import asyncio
from typing import Any

import yfinance as yf

from mcp_servers.shared.errors import DataSourceError, NotFoundError


async def fetch_price_history(ticker: str, period: str = "3mo") -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.history(period=period, auto_adjust=False)
        if df.empty:
            raise NotFoundError(resource="price_history", identifier=ticker)
        return [
            {
                "date": idx.strftime("%Y-%m-%d"),
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": int(row["Volume"]),
            }
            for idx, row in df.iterrows()
        ]

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


async def fetch_financials_block(ticker: str, period: str = "annual") -> dict[str, Any]:
    def _sync() -> dict[str, Any]:
        t = yf.Ticker(ticker)
        df = t.income_stmt if period == "annual" else t.quarterly_income_stmt
        if df is None or df.empty:
            raise NotFoundError(resource="financials", identifier=ticker)
        # Convert column-keyed DataFrame to dict[date_str, dict[item, float]]
        out: dict[str, Any] = {}
        for col in df.columns:
            col_key = col.strftime("%Y-%m-%d") if hasattr(col, "strftime") else str(col)
            out[col_key] = {str(k): (float(v) if v == v else None) for k, v in df[col].items()}
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e
```

```python
# mcp_servers/us_market/server.py
"""US market MCP server entrypoint."""
from __future__ import annotations

import asyncio

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from . import tools as us_tools

_SERVER = Server("mainstreet-us")


@_SERVER.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="get_company_profile",
            description="Fetch company profile for a US listed company (SEC EDGAR).",
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string", "description": "US ticker, e.g. 'AAPL'"}},
                "required": ["ticker"],
            },
        ),
    ]


@_SERVER.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "get_company_profile":
        result = await us_tools.get_company_profile(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
    raise ValueError(f"unknown tool: {name}")


async def _run() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await _SERVER.run(read_stream, write_stream, _SERVER.create_initialization_options())


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
```

```python
# mcp_servers/us_market/__main__.py
from .server import main

if __name__ == "__main__":
    main()
```

- [ ] **Step 7: Run + commit**

```bash
uv run pytest tests/us_market/ -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add EDGAR client + MCP skeleton + get_company_profile"
```

---

## Task 19: us_market `get_financials`

**Files:**
- Modify: `mcp_servers/us_market/schemas.py` — `UsFinancialPeriod`, `UsFinancials`
- Modify: `mcp_servers/us_market/tools.py` — `get_financials`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_financials.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_financials.py
import pytest

from mcp_servers.us_market.tools import get_financials
from mcp_servers.us_market.schemas import UsFinancials


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_financials_aapl_annual():
    f = await get_financials(ticker="AAPL", period="annual")
    assert isinstance(f, UsFinancials)
    assert f.ticker == "AAPL"
    assert f.period == "annual"
    assert len(f.periods) >= 2
    p = f.periods[0]
    assert p.line_items
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class UsFinancialPeriod(BaseModel):
    model_config = ConfigDict(frozen=True)

    period_end: str  # YYYY-MM-DD
    line_items: dict[str, float | None]


class UsFinancials(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: Literal["annual", "quarterly"]
    periods: list[UsFinancialPeriod]
```

- [ ] **Step 3: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from typing import Literal

from .schemas import UsFinancialPeriod, UsFinancials
from .yfinance_client import fetch_financials_block


async def get_financials(
    ticker: str, period: Literal["annual", "quarterly"] = "annual"
) -> UsFinancials:
    """Fetch annual or quarterly financials (income statement) for a US company via yfinance."""
    block = await fetch_financials_block(ticker, period=period)
    periods = [
        UsFinancialPeriod(period_end=k, line_items=v)
        for k, v in sorted(block.items(), reverse=True)
    ]
    return UsFinancials(ticker=ticker.upper(), period=period, periods=periods)
```

- [ ] **Step 4: Register**

```python
# Append in mcp_servers/us_market/server.py list_tools()
        Tool(
            name="get_financials",
            description="Fetch annual or quarterly income-statement financials for a US company (yfinance).",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "period": {"type": "string", "enum": ["annual", "quarterly"], "default": "annual"},
                },
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_financials":
        result = await us_tools.get_financials(
            ticker=arguments["ticker"], period=arguments.get("period", "annual")
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 5: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_financials.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_financials tool"
```

---

## Task 20: us_market `get_sec_filing`

**Files:**
- Modify: `mcp_servers/us_market/edgar_client.py` — `fetch_recent_filings`, `fetch_filing_text`
- Modify: `mcp_servers/us_market/schemas.py` — `SecFiling`, `SecFilings`
- Modify: `mcp_servers/us_market/tools.py` — `get_sec_filing`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_sec_filing.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_sec_filing.py
import pytest

from mcp_servers.us_market.tools import get_sec_filing
from mcp_servers.us_market.schemas import SecFilings


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_recent_10ks_for_aapl():
    res = await get_sec_filing(ticker="AAPL", form_type="10-K", n=2)
    assert isinstance(res, SecFilings)
    assert res.ticker == "AAPL"
    assert res.form_type == "10-K"
    assert len(res.filings) <= 2
    assert all(f.accession_number for f in res.filings)
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class SecFiling(BaseModel):
    model_config = ConfigDict(frozen=True)

    accession_number: str
    form_type: str
    filed_date: str
    period_of_report: str | None
    primary_document: str
    primary_doc_url: str


class SecFilings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    form_type: str
    filings: list[SecFiling]
```

- [ ] **Step 3: Add EDGAR methods**

```python
# Append to mcp_servers/us_market/edgar_client.py inside class EdgarClient
    async def fetch_recent_filings(
        self, ticker: str, form_type: str, n: int = 4
    ) -> list[dict[str, str]]:
        sub = await self.fetch_submissions(ticker)
        cik = f"{int(sub.get('cik', 0)):010d}"
        recent = sub.get("filings", {}).get("recent", {})
        forms: list[str] = recent.get("form", [])
        accs: list[str] = recent.get("accessionNumber", [])
        filed: list[str] = recent.get("filingDate", [])
        periods: list[str] = recent.get("reportDate", [])
        primaries: list[str] = recent.get("primaryDocument", [])
        out: list[dict[str, str]] = []
        for i, form in enumerate(forms):
            if form != form_type:
                continue
            acc_no_dash = accs[i].replace("-", "")
            primary = primaries[i] if i < len(primaries) else ""
            primary_url = f"{EDGAR_WWW}/Archives/edgar/data/{int(cik)}/{acc_no_dash}/{primary}"
            out.append({
                "accession_number": accs[i],
                "form_type": form,
                "filed_date": filed[i] if i < len(filed) else "",
                "period_of_report": periods[i] if i < len(periods) else "",
                "primary_document": primary,
                "primary_doc_url": primary_url,
            })
            if len(out) >= n:
                break
        return out
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from .schemas import SecFiling, SecFilings


async def get_sec_filing(ticker: str, form_type: str, n: int = 4) -> SecFilings:
    """Fetch most recent SEC filings of a given form type (10-K / 10-Q / 8-K / DEF 14A) for a US company.

    Returns metadata + URLs for the primary documents (HTML).
    """
    async with EdgarClient() as client:
        rows = await client.fetch_recent_filings(ticker, form_type=form_type, n=n)
    filings = [
        SecFiling(
            accession_number=r["accession_number"],
            form_type=r["form_type"],
            filed_date=r["filed_date"],
            period_of_report=r.get("period_of_report") or None,
            primary_document=r["primary_document"],
            primary_doc_url=r["primary_doc_url"],
        )
        for r in rows
    ]
    return SecFilings(ticker=ticker.upper(), form_type=form_type, filings=filings)
```

- [ ] **Step 5: Register**

```python
# Append in list_tools()
        Tool(
            name="get_sec_filing",
            description="Fetch most recent SEC filings (10-K/10-Q/8-K/DEF 14A) for a US company.",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "form_type": {"type": "string"},
                    "n": {"type": "integer", "default": 4, "minimum": 1, "maximum": 20},
                },
                "required": ["ticker", "form_type"],
            },
        ),
```

```python
# In call_tool
    if name == "get_sec_filing":
        result = await us_tools.get_sec_filing(
            ticker=arguments["ticker"],
            form_type=arguments["form_type"],
            n=arguments.get("n", 4),
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_sec_filing.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_sec_filing tool"
```

---

## Task 21: us_market `get_price_history`

**Files:**
- Modify: `mcp_servers/us_market/schemas.py` — `UsPriceBar`, `UsPriceHistory`
- Modify: `mcp_servers/us_market/tools.py` — `get_price_history`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_price_history.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_price_history.py
import pytest

from mcp_servers.us_market.tools import get_price_history
from mcp_servers.us_market.schemas import UsPriceHistory


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_price_history_aapl():
    h = await get_price_history(ticker="AAPL", period="3mo")
    assert isinstance(h, UsPriceHistory)
    assert h.ticker == "AAPL"
    assert len(h.bars) > 30
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class UsPriceBar(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class UsPriceHistory(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    period: str
    bars: list[UsPriceBar]
```

- [ ] **Step 3: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from .schemas import UsPriceBar, UsPriceHistory
from .yfinance_client import fetch_price_history as _yf_history


async def get_price_history(ticker: str, period: str = "3mo") -> UsPriceHistory:
    """Fetch daily OHLCV bars for a US ticker via yfinance."""
    bars_raw = await _yf_history(ticker, period=period)
    bars = [UsPriceBar(**b) for b in bars_raw]
    return UsPriceHistory(ticker=ticker.upper(), period=period, bars=bars)
```

- [ ] **Step 4: Register**

```python
# Append in list_tools()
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
```

```python
# In call_tool
    if name == "get_price_history":
        result = await us_tools.get_price_history(
            ticker=arguments["ticker"], period=arguments.get("period", "3mo")
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 5: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_price_history.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_price_history tool"
```

---

## Task 22: us_market `get_etf_holdings`

**Files:**
- Modify: `mcp_servers/us_market/yfinance_client.py` — `fetch_etf_holdings`
- Modify: `mcp_servers/us_market/schemas.py` — `UsEtfHolding`, `UsEtfHoldings`
- Modify: `mcp_servers/us_market/tools.py` — `get_etf_holdings`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_etf_holdings.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_etf_holdings.py
import pytest

from mcp_servers.us_market.tools import get_etf_holdings
from mcp_servers.us_market.schemas import UsEtfHoldings


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_etf_holdings_voo():
    h = await get_etf_holdings(ticker="VOO")
    assert isinstance(h, UsEtfHoldings)
    assert h.ticker == "VOO"
    assert len(h.holdings) >= 5
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class UsEtfHolding(BaseModel):
    model_config = ConfigDict(frozen=True)

    holding_ticker: str
    name: str | None
    weight_pct: float


class UsEtfHoldings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    holdings: list[UsEtfHolding]
```

- [ ] **Step 3: Add yfinance helper**

```python
# Append to mcp_servers/us_market/yfinance_client.py
async def fetch_etf_holdings(ticker: str) -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        # yfinance exposes top-10 ETF holdings on .funds_data.top_holdings
        fd = getattr(t, "funds_data", None)
        if fd is None:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        try:
            df = fd.top_holdings
        except Exception as e:
            raise NotFoundError(resource="etf_holdings", identifier=ticker) from e
        if df is None or df.empty:
            raise NotFoundError(resource="etf_holdings", identifier=ticker)
        out: list[dict[str, Any]] = []
        for sym, row in df.iterrows():
            out.append({
                "holding_ticker": str(sym),
                "name": str(row.get("Name", "")) or None,
                "weight_pct": float(row.get("Holding Percent", 0.0)) * 100,
            })
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from .schemas import UsEtfHolding, UsEtfHoldings
from .yfinance_client import fetch_etf_holdings as _yf_etf


async def get_etf_holdings(ticker: str) -> UsEtfHoldings:
    """Fetch top holdings of a US-listed ETF (e.g. VOO, VTI, QQQ) via yfinance.

    Note: yfinance only exposes top-10 holdings. For full constituents use the issuer's site.
    """
    rows = await _yf_etf(ticker)
    holdings = [UsEtfHolding(**r) for r in rows]
    return UsEtfHoldings(ticker=ticker.upper(), holdings=holdings)
```

- [ ] **Step 5: Register**

```python
# Append in list_tools()
        Tool(
            name="get_etf_holdings",
            description="Fetch top-10 holdings of a US ETF via yfinance.",
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_etf_holdings":
        result = await us_tools.get_etf_holdings(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_etf_holdings.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_etf_holdings tool"
```

---

## Task 23: us_market `get_insider_trades` (EDGAR Form 4)

**Files:**
- Modify: `mcp_servers/us_market/edgar_client.py` — `fetch_insider_trades`
- Modify: `mcp_servers/us_market/schemas.py` — `InsiderTrade`, `InsiderTrades`
- Modify: `mcp_servers/us_market/tools.py` — `get_insider_trades`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_insider_trades.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_insider_trades.py
import pytest

from mcp_servers.us_market.tools import get_insider_trades
from mcp_servers.us_market.schemas import InsiderTrades


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_insider_trades_aapl():
    t = await get_insider_trades(ticker="AAPL", n=10)
    assert isinstance(t, InsiderTrades)
    assert t.ticker == "AAPL"
    assert isinstance(t.trades, list)
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class InsiderTrade(BaseModel):
    model_config = ConfigDict(frozen=True)

    accession_number: str
    filed_date: str
    primary_doc_url: str
    insider_summary: str | None  # not always parseable from index


class InsiderTrades(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    trades: list[InsiderTrade]
```

- [ ] **Step 3: Reuse `fetch_recent_filings` for Form 4**

No new EDGAR method needed — Form 4 is just another form_type filtered through the existing `fetch_recent_filings`.

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from .schemas import InsiderTrade, InsiderTrades


async def get_insider_trades(ticker: str, n: int = 10) -> InsiderTrades:
    """Fetch most recent insider Form 4 filings for a US company.

    Returns filing metadata + URLs. Parsing the XML to extract buy/sell amounts is left to v2.
    """
    async with EdgarClient() as client:
        rows = await client.fetch_recent_filings(ticker, form_type="4", n=n)
    trades = [
        InsiderTrade(
            accession_number=r["accession_number"],
            filed_date=r["filed_date"],
            primary_doc_url=r["primary_doc_url"],
            insider_summary=None,
        )
        for r in rows
    ]
    return InsiderTrades(ticker=ticker.upper(), trades=trades)
```

- [ ] **Step 5: Register**

```python
# Append in list_tools()
        Tool(
            name="get_insider_trades",
            description="Fetch most recent insider Form 4 filings for a US company (metadata + URLs).",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "n": {"type": "integer", "default": 10, "minimum": 1, "maximum": 50},
                },
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_insider_trades":
        result = await us_tools.get_insider_trades(
            ticker=arguments["ticker"], n=arguments.get("n", 10)
        )
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_insider_trades.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_insider_trades tool (Form 4 metadata)"
```

---

## Task 24: us_market `get_earnings_press_release`

**Files:**
- Modify: `mcp_servers/us_market/yfinance_client.py` — `fetch_earnings_dates`
- Modify: `mcp_servers/us_market/schemas.py` — `EarningsRelease`, `EarningsReleases`
- Modify: `mcp_servers/us_market/tools.py` — `get_earnings_press_release`
- Modify: `mcp_servers/us_market/server.py` — register
- Test: `tests/us_market/test_tools_get_earnings_press_release.py`

- [ ] **Step 1: Write failing test**

```python
# tests/us_market/test_tools_get_earnings_press_release.py
import pytest

from mcp_servers.us_market.tools import get_earnings_press_release
from mcp_servers.us_market.schemas import EarningsReleases


@pytest.mark.asyncio
@pytest.mark.vcr
async def test_get_earnings_press_release_aapl():
    r = await get_earnings_press_release(ticker="AAPL")
    assert isinstance(r, EarningsReleases)
    assert r.ticker == "AAPL"
    assert len(r.releases) >= 1
    rel = r.releases[0]
    assert rel.date
```

- [ ] **Step 2: Extend schemas**

```python
# Append to mcp_servers/us_market/schemas.py
class EarningsRelease(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: str  # YYYY-MM-DD
    eps_estimate: float | None
    eps_reported: float | None
    surprise_pct: float | None


class EarningsReleases(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticker: str
    releases: list[EarningsRelease]
```

- [ ] **Step 3: Add yfinance helper**

```python
# Append to mcp_servers/us_market/yfinance_client.py
async def fetch_earnings_dates(ticker: str, limit: int = 8) -> list[dict[str, Any]]:
    def _sync() -> list[dict[str, Any]]:
        t = yf.Ticker(ticker)
        df = t.get_earnings_dates(limit=limit)
        if df is None or df.empty:
            raise NotFoundError(resource="earnings_dates", identifier=ticker)
        out: list[dict[str, Any]] = []
        for idx, row in df.iterrows():
            out.append({
                "date": idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx),
                "eps_estimate": _safe_float(row.get("EPS Estimate")),
                "eps_reported": _safe_float(row.get("Reported EPS")),
                "surprise_pct": _safe_float(row.get("Surprise(%)")),
            })
        return out

    try:
        return await asyncio.to_thread(_sync)
    except NotFoundError:
        raise
    except Exception as e:
        raise DataSourceError(source="yfinance", message=str(e)) from e


def _safe_float(v: Any) -> float | None:
    try:
        if v is None or v != v:  # NaN
            return None
        return float(v)
    except (TypeError, ValueError):
        return None
```

- [ ] **Step 4: Implement tool**

```python
# Append to mcp_servers/us_market/tools.py
from .schemas import EarningsRelease, EarningsReleases
from .yfinance_client import fetch_earnings_dates


async def get_earnings_press_release(ticker: str) -> EarningsReleases:
    """Fetch recent earnings dates with EPS estimate vs reported + surprise % for a US company.

    Note: full press release HTML/PDF is on the company's IR page; v2 will parse it.
    """
    rows = await fetch_earnings_dates(ticker, limit=8)
    releases = [
        EarningsRelease(
            date=r["date"],
            eps_estimate=r.get("eps_estimate"),
            eps_reported=r.get("eps_reported"),
            surprise_pct=r.get("surprise_pct"),
        )
        for r in rows
    ]
    return EarningsReleases(ticker=ticker.upper(), releases=releases)
```

- [ ] **Step 5: Register**

```python
# Append in list_tools()
        Tool(
            name="get_earnings_press_release",
            description="Fetch recent earnings dates and EPS surprise for a US company (yfinance).",
            inputSchema={
                "type": "object",
                "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"],
            },
        ),
```

```python
# In call_tool
    if name == "get_earnings_press_release":
        result = await us_tools.get_earnings_press_release(ticker=arguments["ticker"])
        return [TextContent(type="text", text=result.model_dump_json(indent=2))]
```

- [ ] **Step 6: Run + commit**

```bash
uv run pytest tests/us_market/test_tools_get_earnings_press_release.py -v
git add mcp_servers/us_market tests/us_market tests/cassettes
git commit -m "feat(us_market): add get_earnings_press_release tool"
```

---

## Task 25: Claude Desktop wiring + smoke test script

**Files:**
- Create: `docs/claude-desktop-setup.md`
- Create: `scripts/verify_setup.py`
- Modify: `README.md` — add link to setup doc

- [ ] **Step 1: Write smoke-test script**

```python
# scripts/verify_setup.py
"""Verify MCP servers can be imported and answer a sample call.

Run: `uv run python scripts/verify_setup.py`
"""
import asyncio

from mcp_servers.tw_market.tools import get_company_profile as tw_profile
from mcp_servers.us_market.tools import get_company_profile as us_profile


async def main() -> None:
    print("[1/2] tw_market: fetching 2330.TW profile…")
    tw = await tw_profile(ticker="2330.TW")
    print(f"  -> {tw.ticker} {tw.name_zh} ({tw.industry})")
    print("[2/2] us_market: fetching AAPL profile…")
    us = await us_profile(ticker="AAPL")
    print(f"  -> {us.ticker} {us.name} (CIK {us.cik})")
    print("OK")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Write Claude Desktop setup doc**

```markdown
# Wiring mainstreet-invest into Claude Desktop

This guide assumes you've installed `mainstreet-invest` and `uv sync --all-extras` works.

## 1. Find your Claude Desktop config

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

If the file doesn't exist, create it.

## 2. Add the MCP servers

Add the following entries (replace `/ABS/PATH/TO/mainstreet-invest` with your repo path):

```json
{
  "mcpServers": {
    "mainstreet-tw": {
      "command": "uv",
      "args": ["--directory", "/ABS/PATH/TO/mainstreet-invest", "run", "mainstreet-tw"]
    },
    "mainstreet-us": {
      "command": "uv",
      "args": ["--directory", "/ABS/PATH/TO/mainstreet-invest", "run", "mainstreet-us"]
    }
  }
}
```

## 3. Restart Claude Desktop

Quit completely (cmd-Q on macOS) and re-open. You should see a new tools indicator.

## 4. Verify

In a new chat, ask:

> What's the company profile for 2330.TW?

Claude will call `mainstreet-tw.get_company_profile` and return the data.

## Troubleshooting

- **Tools don't appear:** Check Claude Desktop logs at:
  - macOS: `~/Library/Logs/Claude/mcp*.log`
- **`uv: command not found`:** Use the full path to `uv` (e.g. `/Users/you/.local/bin/uv`).
- **Smoke test:** Run `uv run python scripts/verify_setup.py` from the repo root to confirm tools work outside Claude Desktop.
```

- [ ] **Step 3: Run smoke test**

Run: `uv run python scripts/verify_setup.py`
Expected: prints `OK`.

- [ ] **Step 4: Commit**

```bash
git add scripts/ docs/claude-desktop-setup.md
git commit -m "docs: add Claude Desktop wiring guide and smoke test"
```

---

## Task 26: README polish + architecture doc + final coverage check

**Files:**
- Modify: `README.md` — add features list, links
- Create: `docs/architecture/data-flow.md`

- [ ] **Step 1: Update README**

Replace `README.md` body (everything below the existing Status section) with:

```markdown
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

## Wiring into Claude Desktop

See [`docs/claude-desktop-setup.md`](docs/claude-desktop-setup.md).

## Quickstart

```bash
uv sync --all-extras
uv run pytest                                  # ≥80% coverage
uv run python scripts/verify_setup.py          # smoke test
```

## Architecture

See [`docs/architecture/data-flow.md`](docs/architecture/data-flow.md).

## What's coming next

See [`docs/superpowers/specs/2026-04-25-mainstreet-invest-design.md`](docs/superpowers/specs/2026-04-25-mainstreet-invest-design.md) for the full v1 design.
- P3: `portfolio` MCP server + `log-trade` + `etf-health-check` skills
- P4: 5 remaining skills (DD x2 / industry-watch / earnings-watch / annual-portfolio-review)
- v2: multi-agent orchestrator (LangGraph)
```

- [ ] **Step 2: Write architecture doc**

```markdown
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
                  │ TwseClient│ │MopsClient│ │yfinance │  │ EdgarClient│
                  │ TWSE      │ │MOPS HTML│ │(threadpool)│ │SEC EDGAR  │
                  │ OpenAPI   │ │/PDF     │  └────────┘  └────────────┘
                  └─────┬─────┘ └────┬────┘
                        │            │
                        └─────┬──────┘
                              │ httpx + hishel cache + token bucket
                              ▼
                     ┌────────────────────┐
                     │ mcp_servers.shared │
                     │ http / cache /     │
                     │ ratelimit / errors │
                     └────────────────────┘
```

## Layering

- **Tools** (`tools.py`) — per-server, async functions returning Pydantic types. The MCP-facing surface.
- **Clients** (`*_client.py`) — per-data-source. Handle URLs, rate limits, error mapping. Return raw dicts.
- **Shared infra** (`mcp_servers/shared/`) — HTTP factory, async token bucket, schemas, errors, logger.

Tools depend on clients; clients depend on shared. Servers depend on tools.

## Caching

- All HTTP responses are cached in `~/.mainstreet-invest/.cache/http/` via hishel + SQLite for 1 day.
- VCR cassettes (`tests/cassettes/`) replay recorded responses in tests; no network in CI.

## Rate limits

- TWSE: 3 req/s burst-3 (conservative).
- MOPS: 2 req/s burst-2 (HTML scraping; gentler).
- EDGAR: 8 req/s burst-8 (under SEC's 10 req/s policy).
- yfinance: bounded by yfinance's own thread-safety; we run it in a threadpool.

## Errors

`MainstreetError` hierarchy:
- `DataSourceError` — upstream HTTP / parse failure.
  - `RateLimitError` — 429 with optional `retry_after_seconds`.
- `NotFoundError` — ticker / resource doesn't exist.
- `ValidationError` — local payload validation.

Tools surface these as MCP tool errors; clients raise them at the boundary.
```

- [ ] **Step 3: Run final coverage check**

Run: `uv run pytest --cov=mcp_servers --cov-report=term-missing --cov-fail-under=80`
Expected: PASS with coverage ≥ 80%.

If coverage < 80%, add tests for the uncovered branches in the listed files. Common gaps to fill:
- Error paths in clients (mock 429, 500 with respx)
- `_pct` / `_float_or_none` helpers with edge values

- [ ] **Step 4: Run full lint + type + test**

Run: `uv run ruff check . && uv run ruff format --check . && uv run mypy mcp_servers && uv run pytest`
Expected: all PASS.

- [ ] **Step 5: Commit + tag**

```bash
git add README.md docs/architecture
git commit -m "docs: polish README + add architecture doc + final coverage check"
git tag v0.1.0
```

---

## Acceptance Criteria (P1+P2 done)

- [ ] `uv sync --all-extras` works on a fresh clone
- [ ] `uv run pytest --cov-fail-under=80` passes
- [ ] `uv run python scripts/verify_setup.py` prints `OK`
- [ ] Both MCP servers boot in Claude Desktop after wiring per `docs/claude-desktop-setup.md`
- [ ] In Claude Desktop: a sample call to `mainstreet-tw.get_company_profile(ticker="2330.TW")` returns valid data
- [ ] In Claude Desktop: a sample call to `mainstreet-us.get_sec_filing(ticker="AAPL", form_type="10-K", n=2)` returns 2 filings with URLs
- [ ] No hardcoded secrets; no API keys required for any tool
- [ ] CI green on GitHub Actions

---

## Post-plan: write P3 plan next

Once P1+P2 ships, the next plan to write is **P3: portfolio MCP server + `log-trade` skill + `etf-health-check` skill**. That plan will reference this one for shared infra patterns and add a third MCP server reading `~/.mainstreet-invest/portfolio.yaml`.
