import json
import logging
from collections import OrderedDict
from typing import Any, Dict, List
from .redis_memory import RedisMemory
from config.settings import get_settings

logger = logging.getLogger(__name__)


class MemoryManager:
    def __init__(self):
        self.redis = RedisMemory()
        self.local_memory: OrderedDict[str, List[Dict[str, Any]]] = OrderedDict()
        self._history_limit = get_settings().memory_history_max_messages
        self._local_session_limit = 1_000

    def _cache_history(self, session_id: str, history: List[Dict[str, Any]]) -> None:
        self.local_memory.pop(session_id, None)
        self.local_memory[session_id] = history[-self._history_limit :]
        while len(self.local_memory) > self._local_session_limit:
            self.local_memory.popitem(last=False)

    async def health(self) -> bool:
        return await self.redis.health()

    async def add_message(self, session_id: str, message: Dict[str, Any]):
        safe_message = {
            "role": str(message.get("role", "user"))[:20],
            "content": str(message.get("content", ""))[:4_000],
        }
        history = self.local_memory.get(session_id, []).copy()
        history.append(safe_message)
        self._cache_history(session_id, history)
        try:
            await self.redis.append_history(f"history:{session_id}", safe_message)
        except Exception as exc:
            logger.warning("Redis history write failed: %s", type(exc).__name__)

    async def get_history(self, session_id: str) -> List[Dict[str, Any]]:
        try:
            data = await self.redis.lrange(
                f"history:{session_id}", 0, self._history_limit - 1
            )
            history = []
            for item in reversed(data):
                try:
                    value = json.loads(item)
                except (ValueError, TypeError):
                    continue
                if isinstance(value, dict) and value.get("role") in ("user", "assistant"):
                    history.append({
                        "role": value["role"],
                        "content": str(value.get("content", ""))[:4_000],
                    })
            self._cache_history(session_id, history)
            return history
        except Exception as exc:
            logger.warning("Redis history read failed: %s", type(exc).__name__)
            return self.local_memory.get(session_id, []).copy()

    async def clear_session(self, session_id: str):
        self.local_memory.pop(session_id, None)
        try:
            await self.redis.delete(f"history:{session_id}")
        except Exception as exc:
            logger.warning("Redis session delete failed: %s", type(exc).__name__)

    async def close(self) -> None:
        """Close the underlying Redis connection."""
        await self.redis.close()
