import pytest
from services.rate_limiter import RateLimiter


@pytest.mark.asyncio
async def test_acquire_does_not_block_when_under_limit():
    limiter = RateLimiter(calls=10, period=60)
    for _ in range(5):
        await limiter.acquire()


@pytest.mark.asyncio
async def test_acquire_blocks_when_over_limit():
    limiter = RateLimiter(calls=2, period=10)
    await limiter.acquire()
    await limiter.acquire()

    import asyncio
    import time
    start = time.time()
    await asyncio.wait_for(limiter.acquire(), timeout=12)
    elapsed = time.time() - start
    assert elapsed >= 8


@pytest.mark.asyncio
async def test_timestamps_cleaned_after_period():
    limiter = RateLimiter(calls=2, period=1)
    await limiter.acquire()
    await limiter.acquire()
    import asyncio
    await asyncio.sleep(1.1)
    await limiter.acquire()


@pytest.mark.asyncio
async def test_concurrent_calls_respect_limit():
    limiter = RateLimiter(calls=5, period=10)
    for _ in range(5):
        await limiter.acquire()
    import asyncio
    import time
    start = time.time()
    await asyncio.wait_for(limiter.acquire(), timeout=12)
    elapsed = time.time() - start
    assert elapsed >= 8
