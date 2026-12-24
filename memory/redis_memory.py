import os
import json
import redis.asyncio as redis

from config.settings import get_settings


class RedisMemory:
    def __init__(self):
        self.client = redis.from_url(
            os.getenv("REDIS_URL", get_settings().redis_url),
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
            max_connections=32,
        )
        self.history_max_messages = get_settings().memory_history_max_messages
        self.ttl_seconds = get_settings().memory_ttl_seconds

    async def delete(self, key: str) -> None:
        await self.client.delete(key)

    async def append_history(self, key: str, message: dict) -> None:
        encoded = json.dumps(message, ensure_ascii=False)
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.lpush(key, encoded)
            pipe.ltrim(key, 0, self.history_max_messages - 1)
            pipe.expire(key, self.ttl_seconds)
            await pipe.execute()

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        return await self.client.lrange(key, start, end)

    async def health(self) -> bool:
        try:
            await self.client.ping()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        """Close the Redis connection pool."""
        await self.client.aclose()
