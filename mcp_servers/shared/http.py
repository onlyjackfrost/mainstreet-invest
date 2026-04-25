"""Shared httpx async client factory with hishel SQLite cache + UA.

Public surface:
    - ``default_user_agent(scope)`` builds a per-server User-Agent string.
    - ``build_client(scope=..., cache_dir=...)`` is an ``async with`` context
      manager that yields a configured ``httpx.AsyncClient`` with a hishel
      cache layered transparently in front of the network transport.

Hishel 1.x notes
----------------
The hishel 1.x API differs significantly from the 0.x examples that floated
around. In 1.x:

* The httpx integration lives in ``hishel.httpx`` (re-exporting
  ``AsyncCacheTransport``); the kwarg is ``next_transport=`` (not
  ``transport=``).
* Storage is ``hishel.AsyncSqliteStorage`` (lowercase ``s``) and takes
  ``database_path=`` / ``default_ttl=``; there is no ``connection=None`` or
  ``ttl=`` kwarg.
* Caching follows RFC 9111 by default via ``SpecificationPolicy``; responses
  without ``Cache-Control`` (or other freshness signals) are *not* stored.
  For sources that omit cache headers we can pass per-request hishel
  extensions (``hishel_ttl``) at call sites.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from hishel import AsyncSqliteStorage
from hishel.httpx import AsyncCacheTransport

PROJECT_USER_AGENT = (
    "mainstreet-invest/0.1.0 (+https://github.com/your-org/mainstreet-invest)"
)
DEFAULT_TIMEOUT_S = 15.0
DEFAULT_CACHE_TTL_S = 86_400.0  # 1 day
DEFAULT_CACHE_DIR = Path.home() / ".mainstreet-invest" / ".cache" / "http"
CACHE_DB_NAME = "hishel_cache.db"


def default_user_agent(scope: str) -> str:
    """Per-server User-Agent so upstreams (SEC, TWSE, ...) can identify callers.

    Args:
        scope: Short identifier of the calling server, e.g. ``"tw_market"``.

    Returns:
        A User-Agent string of the form
        ``"mainstreet-invest/0.1.0 (...) scope/<scope>"``.
    """
    return f"{PROJECT_USER_AGENT} scope/{scope}"


def _build_storage(cache_dir: Path) -> AsyncSqliteStorage:
    cache_dir.mkdir(parents=True, exist_ok=True)
    return AsyncSqliteStorage(
        database_path=cache_dir / CACHE_DB_NAME,
        default_ttl=DEFAULT_CACHE_TTL_S,
    )


@asynccontextmanager
async def build_client(
    *,
    scope: str,
    cache_dir: Path | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> AsyncIterator[httpx.AsyncClient]:
    """Yield an async httpx client wired up with hishel SQLite caching.

    Usage::

        async with build_client(scope="tw_market") as client:
            response = await client.get(url)

    Args:
        scope: Short identifier of the caller (used in the UA header).
        cache_dir: Directory to store the SQLite cache DB. Defaults to
            ``~/.mainstreet-invest/.cache/http``.
        timeout_s: Per-request timeout in seconds.

    Yields:
        An ``httpx.AsyncClient`` configured with the project User-Agent and a
        hishel cache transport.
    """
    cache_dir = cache_dir or DEFAULT_CACHE_DIR
    storage = _build_storage(cache_dir)
    transport = AsyncCacheTransport(
        next_transport=httpx.AsyncHTTPTransport(),
        storage=storage,
    )
    headers = {
        "User-Agent": default_user_agent(scope),
        "Accept": "application/json, text/html, */*",
    }
    async with httpx.AsyncClient(
        transport=transport,
        headers=headers,
        timeout=timeout_s,
    ) as client:
        yield client
