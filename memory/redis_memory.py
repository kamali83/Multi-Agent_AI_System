"""Redis-backed conversation memory.

Provides short-term and session-scoped memory using Redis. Each session
gets its own key namespace so multiple users can run concurrently.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import redis.asyncio as aioredis

from config.settings import get_settings

logger = logging.getLogger(__name__)


class RedisMemory:
    """Async Redis memory store for multi-turn conversations."""

    def __init__(self, redis_url: str | None = None) -> None:
        settings = get_settings()
        self._url = redis_url or settings.redis_url
        self._ttl = settings.memory_ttl_seconds
        self._redis: aioredis.Redis | None = None

    async def connect(self) -> None:
        if self._redis is None:
            self._redis = aioredis.from_url(self._url, decode_responses=True)
            logger.info("Connected to Redis at %s", self._url)

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()
            self._redis = None

    # ── key helpers ──────────────────────────────────────────────────────
    @staticmethod
    def _key(session_id: str, agent_name: str) -> str:
        return f"memory:{session_id}:{agent_name}"

    # ── public API ───────────────────────────────────────────────────────
    async def save_turn(
        self, session_id: str, agent_name: str, role: str, content: str
    ) -> None:
        """Append one message turn to the session's history."""
        await self.connect()
        key = self._key(session_id, agent_name)
        entry = json.dumps({"role": role, "content": content})
        assert self._redis is not None
        await self._redis.rpush(key, entry)
        await self._redis.expire(key, self._ttl)

    async def get_history(
        self, session_id: str, agent_name: str, limit: int = 50
    ) -> list[dict[str, str]]:
        """Retrieve the last *limit* messages for a session/agent pair."""
        await self.connect()
        key = self._key(session_id, agent_name)
        assert self._redis is not None
        raw_items = await self._redis.lrange(key, -limit, -1)
        return [json.loads(item) for item in raw_items]

    async def clear_session(self, session_id: str) -> int:
        """Delete all memory keys for a session. Returns count of keys deleted."""
        await self.connect()
        pattern = f"memory:{session_id}:*"
        assert self._redis is not None
        keys = [k async for k in self._redis.scan_iter(match=pattern, count=200)]
        if keys:
            return await self._redis.delete(*keys)
        return 0

    async def health(self) -> bool:
        """Return True if Redis is reachable."""
        try:
            await self.connect()
            assert self._redis is not None
            return await self._redis.ping()
        except Exception:
            return False
