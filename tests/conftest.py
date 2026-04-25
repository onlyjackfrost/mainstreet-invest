"""Shared pytest fixtures, including VCR config for cassette-based HTTP tests.

VCR cassettes record real upstream responses on first run and replay them on
subsequent runs (offline-friendly CI). The ``isolate_http_cache`` autouse
fixture redirects the on-disk hishel cache into a per-test ``tmp_path`` so the
two layers don't interfere — without this, hishel can short-circuit a request
from a previous test and VCR never sees it (so no cassette is recorded for
that test).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator

    from _pytest.monkeypatch import MonkeyPatch


@pytest.fixture(scope="module")
def vcr_config() -> dict[str, object]:
    return {
        "filter_headers": ["authorization", "user-agent", "cookie"],
        "record_mode": "once",
        "cassette_library_dir": "tests/cassettes",
    }


@pytest.fixture(autouse=True)
def isolate_http_cache(tmp_path: Path, monkeypatch: MonkeyPatch) -> Iterator[None]:
    """Point the shared http client cache at a per-test tmp dir.

    Prevents hishel cache hits from one test masking the request VCR needs to
    record/replay in another test.
    """
    monkeypatch.setattr(
        "mcp_servers.shared.http.DEFAULT_CACHE_DIR",
        tmp_path / "hishel",
    )
    yield
