"""Unified three-layer memory manager.

Layers:
1. Short-term (working memory) — last N messages in current session, in-memory dict
2. Session memory — full conversation history in Redis (RedisMemory)
3. Long-term memory — important facts stored in FAISS vector store for semantic recall
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from memory.redis_memory import RedisMemory
from vectorstore.faiss_store import FAISSVectorStore

logger = logging.getLogger(__name__)


class MemoryManager:
    """Coordinates three memory layers for multi-agent conversations."""

    def __init__(
        self,
        redis_memory: RedisMemory,
        vector_store: FAISSVectorStore | None = None,
    ) -> None:
        self.short_term: dict[str, list[dict[str, Any]]] = {}  # session_id -> messages
        self.session = redis_memory
        self.long_term = vector_store
        self.max_short_term = 20  # max messages in working memory

    # ── message lifecycle ─────────────────────────────────────────────────

    async def add_message(
        self, session_id: str, agent_name: str, role: str, content: str
    ) -> None:
        """Add message to all applicable memory layers."""
        msg: dict[str, Any] = {
            "role": role,
            "content": content,
            "agent_name": agent_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # 1. Short-term (in-memory)
        if session_id not in self.short_term:
            self.short_term[session_id] = []
        self.short_term[session_id].append(msg)

        # 2. Session memory (Redis)
        await self.session.save_turn(session_id, agent_name, role, content)

        # 3. Long-term: store messages that look important
        if self._is_important(content):
            await self.store_fact(
                session_id,
                f"{role}: {content}",
                metadata={
                    "agent_name": agent_name,
                    "role": role,
                    "timestamp": msg["timestamp"],
                },
            )

        # 4. Consolidate if short-term overflows
        if len(self.short_term[session_id]) > self.max_short_term:
            await self.summarize_and_consolidate(session_id)

    async def get_context(
        self, session_id: str, agent_name: str, query: str | None = None
    ) -> str:
        """Build a context string for the agent.

        1. Short-term messages (always included)
        2. If query provided, semantic search long-term memory
        3. Return formatted context string
        """
        parts: list[str] = []

        # Short-term context
        messages = self.short_term.get(session_id, [])
        if messages:
            lines = [f"[short-term] {m['role']}: {m['content']}" for m in messages]
            parts.append("## Recent Conversation\n" + "\n".join(lines))

        # Long-term context via semantic search
        if query and self.long_term:
            recalled = await self.search_long_term(query)
            if recalled:
                lines = [
                    f"[long-term] (score: {r['score']:.2f}) {r['text']}"
                    for r in recalled
                ]
                parts.append("## Relevant History\n" + "\n".join(lines))

        return "\n\n".join(parts)

    async def summarize_and_consolidate(self, session_id: str) -> str:
        """Summarize older short-term messages and move summary to long-term memory.

        Takes the oldest messages from short-term, builds a concatenation summary,
        stores it in long-term memory, and trims short-term to max_short_term.
        """
        messages = self.short_term.get(session_id)
        if not messages or len(messages) <= self.max_short_term:
            return ""

        overflow_count = len(messages) - self.max_short_term
        overflowed = messages[:overflow_count]

        # Build concatenation summary (LLM-based summarization is caller's job)
        summary_lines = [f"{m['role']}: {m['content']}" for m in overflowed]
        summary = (
            f"[Summary of {len(overflowed)} older messages from session {session_id}]\n"
            + "\n".join(summary_lines)
        )

        # Store summary in long-term memory
        await self.store_fact(
            session_id,
            summary,
            metadata={
                "type": "conversation_summary",
                "message_count": len(overflowed),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Trim short-term to max_short_term (keep newest)
        self.short_term[session_id] = messages[overflow_count:]

        logger.info(
            "Consolidated %d messages for session %s into long-term memory",
            overflow_count,
            session_id,
        )
        return summary

    # ── long-term memory operations ───────────────────────────────────────

    async def search_long_term(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        """Search long-term memory semantically."""
        if not self.long_term:
            logger.warning("Long-term memory (FAISS) not available for search")
            return []
        return await self.long_term.similarity_search(query, k=k)

    async def store_fact(
        self,
        session_id: str,
        fact: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store an important fact in long-term memory."""
        if not self.long_term:
            logger.debug("Long-term memory not available; skipping fact storage")
            return
        meta = metadata or {}
        meta["session_id"] = session_id
        meta.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        await self.long_term.add_documents([fact], metadatas=[meta])
        logger.debug("Stored fact in long-term memory for session %s", session_id)

    # ── lifecycle ─────────────────────────────────────────────────────────

    async def clear_session(self, session_id: str) -> None:
        """Clear all memory layers for a session."""
        self.short_term.pop(session_id, None)
        await self.session.clear_session(session_id)
        logger.info("Cleared all memory layers for session %s", session_id)

    # ── helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _is_important(text: str) -> bool:
        """Heuristic to detect messages worth storing long-term.

        Checks for indicators like definitions, decisions, preferences,
        errors, or factual statements.
        """
        lower = text.lower()
        keywords = [
            "remember",
            "important",
            "note that",
            "define",
            "decision",
            "prefer",
            "always",
            "never",
            "error",
            "goal",
            "requirement",
        ]
        return any(kw in lower for kw in keywords) or len(text) > 500
