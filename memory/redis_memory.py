import os
import redis.asyncio as redis


class RedisMemory:
    def __init__(self):
        self.client = redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379"),
            decode_responses=True
        )

    async def get(self, key: str) -> str | None:
        return await self.client.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        await self.client.set(key, value, ex=ex)

    async def delete(self, key: str) -> None:
        await self.client.delete(key)

    async def lpush(self, key: str, value: str) -> None:
        await self.client.lpush(key, value)

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        return await self.client.lrange(key, start, end)

    async def health(self) -> bool:
        try:
            await self.client.ping()
            return True
        except Exception:
            return False
