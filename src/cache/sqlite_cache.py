"""SQLite 캐시 레이어."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

import aiosqlite

KST = timezone(timedelta(hours=9))

_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".cache",
    "realestate_cache.db",
)


def _get_db_path() -> str:
    os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
    return _DB_PATH


async def _get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(_get_db_path())
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS api_cache (
            cache_key TEXT PRIMARY KEY,
            response_data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            ttl_seconds INTEGER NOT NULL
        )
        """
    )
    await db.execute(
        "CREATE INDEX IF NOT EXISTS idx_cache_created ON api_cache(created_at)"
    )
    await db.commit()
    return db


async def cache_get(key: str) -> list[dict] | None:
    """캐시에서 데이터를 조회한다. 만료된 경우 None 반환."""
    db = await _get_db()
    try:
        cursor = await db.execute(
            "SELECT response_data, created_at, ttl_seconds FROM api_cache WHERE cache_key = ?",
            (key,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None

        data, created_at, ttl = row
        if ttl != -1:
            created = datetime.fromisoformat(created_at)
            if datetime.now(KST) - created > timedelta(seconds=ttl):
                await db.execute(
                    "DELETE FROM api_cache WHERE cache_key = ?", (key,)
                )
                await db.commit()
                return None

        return json.loads(data)
    finally:
        await db.close()


async def cache_set(key: str, data: list[dict], ttl: int = -1) -> None:
    """캐시에 데이터를 저장한다. ttl=-1이면 무한."""
    db = await _get_db()
    try:
        await db.execute(
            """
            INSERT OR REPLACE INTO api_cache (cache_key, response_data, created_at, ttl_seconds)
            VALUES (?, ?, ?, ?)
            """,
            (key, json.dumps(data, ensure_ascii=False), datetime.now(KST).isoformat(), ttl),
        )
        await db.commit()
    finally:
        await db.close()


async def cache_clear() -> int:
    """만료된 캐시를 정리한다. 삭제된 행 수 반환."""
    db = await _get_db()
    try:
        now = datetime.now(KST).isoformat()
        cursor = await db.execute(
            """
            DELETE FROM api_cache
            WHERE ttl_seconds != -1
            AND datetime(created_at, '+' || ttl_seconds || ' seconds') < datetime(?)
            """,
            (now,),
        )
        await db.commit()
        return cursor.rowcount
    finally:
        await db.close()
