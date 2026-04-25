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
