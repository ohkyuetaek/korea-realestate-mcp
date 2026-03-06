"""SQLite 캐시 테스트."""

import pytest

from src.cache.sqlite_cache import cache_clear, cache_get, cache_set


@pytest.mark.asyncio
async def test_cache_set_and_get():
    """캐시 저장 및 조회."""
    key = "test:trade:202401:1"
    data = [{"apt_name": "테스트아파트", "price_10k_won": 50000}]
    await cache_set(key, data, ttl=-1)
    result = await cache_get(key)
    assert result is not None
    assert len(result) == 1
    assert result[0]["apt_name"] == "테스트아파트"


@pytest.mark.asyncio
async def test_cache_miss():
    """캐시 미스."""
    result = await cache_get("nonexistent:key:202401:1")
    assert result is None


@pytest.mark.asyncio
async def test_cache_expired():
    """만료된 캐시."""
    key = "test:expired:202401:1"
    data = [{"apt_name": "만료테스트"}]
    await cache_set(key, data, ttl=0)  # 즉시 만료
    result = await cache_get(key)
    assert result is None


@pytest.mark.asyncio
async def test_cache_overwrite():
    """캐시 덮어쓰기."""
    key = "test:overwrite:202401:1"
    await cache_set(key, [{"v": 1}], ttl=-1)
    await cache_set(key, [{"v": 2}], ttl=-1)
    result = await cache_get(key)
    assert result is not None
    assert result[0]["v"] == 2


@pytest.mark.asyncio
async def test_cache_clear():
    """캐시 정리."""
    deleted = await cache_clear()
    assert isinstance(deleted, int)
