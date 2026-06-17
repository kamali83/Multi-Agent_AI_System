import logging
from typing import Any, Dict, List, Optional
from .redis_memory import RedisMemory

logger = logging.getLogger(__name__)


class MemoryManager:
    def __init__(self):
        self.redis = RedisMemory()
        self.local_memory: Dict[str, List[Dict[str, Any]]] = {}

    async def health(self) -> bool:
        return await self.redis.health()

    async def set_session(self, session_id: str, data: str):
        try:
            await self.redis.set(f"session:{session_id}", data)
        except Exception as e:
            logger.warning(f"Redis write failed: {e}")

    async def get_session(self, session_id: str) -> Optional[str]:
        try:
            return await self.redis.get(f"session:{session_id}")
        except Exception as e:
            logger.warning(f"Redis read failed: {e}")
            return None

    async def add_message(self, session_id: str, message: Dict[str, Any]):
        if session_id not in self.local_memory:
            self.local_memory[session_id] = []
        self.local_memory[session_id].append(message)

        try:
            await self.redis.lpush(f"history:{session_id}", str(message))
        except Exception as e:
            logger.warning(f"Redis write failed: {e}")

    async def get_history(self, session_id: str) -> List[Dict[str, Any]]:
        if session_id in self.local_memory:
            return self.local_memory[session_id]

        try:
            data = await self.redis.lrange(f"history:{session_id}", 0, -1)
            # data comes back in reverse order because of lpush
            history = []
            for item in reversed(data):
                try:
                    history.append(eval(item))
                except Exception:
                    pass
            self.local_memory[session_id] = history
            return history
        except Exception as e:
            logger.warning(f"Redis read failed: {e}")

        return []

    async def clear_session(self, session_id: str):
        self.local_memory.pop(session_id, None)
        try:
            await self.redis.delete(f"session:{session_id}")
            await self.redis.delete(f"history:{session_id}")
        except Exception as e:
            logger.warning(f"Redis delete failed: {e}")

    def stats(self) -> Dict[str, Any]:
        return {
            "sessions": len(self.local_memory),
            "total_messages": sum(len(v) for v in self.local_memory.values()),
            "redis_enabled": self.redis is not None,
        }
