"""Entity-tracking memory layer.

Extracts and stores entities (people, places, concepts, dates, prices,
URLs) mentioned in conversations. Uses Redis hash maps for persistence
and heuristic-based extraction with no ML model dependency.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis

from config.settings import get_settings

logger = logging.getLogger(__name__)


class EntityMemory:
    """Tracks entities mentioned in conversations for context-aware recall."""

    def __init__(self, redis_url: str | None = None) -> None:
        settings = get_settings()
        self._url = redis_url or settings.redis_url
        self._redis: aioredis.Redis | None = None

    async def _connect(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(self._url, decode_responses=True)
            logger.info("EntityMemory connected to Redis at %s", self._url)
        return self._redis

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()
            self._redis = None

    # ── key helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _entity_key(session_id: str, entity_name: str) -> str:
        safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", entity_name.lower())
        return f"entity:{session_id}:{safe}"

    @staticmethod
    def _index_key(session_id: str) -> str:
        return f"entity_index:{session_id}"

    # ── entity extraction ─────────────────────────────────────────────────

    async def extract_entities(self, text: str) -> list[dict[str, str]]:
        """Extract entities using regex patterns and heuristics.

        Detects:
        - Proper nouns (capitalized words/phrases)
        - Dates and times
        - Prices and monetary amounts
        - Measurements with units
        - URLs
        - Email addresses

        Returns list of {name, type, context}.
        """
        entities: list[dict[str, str]] = []
        seen: set[str] = set()

        def _add(name: str, etype: str) -> None:
            key = f"{etype}:{name.lower()}"
            if key not in seen:
                seen.add(key)
                # Grab surrounding context (up to 80 chars around the match)
                idx = text.lower().find(name.lower())
                if idx >= 0:
                    start = max(0, idx - 40)
                    end = min(len(text), idx + len(name) + 40)
                    ctx = text[start:end].strip()
                else:
                    ctx = name
                entities.append({"name": name, "type": etype, "context": ctx})

        # URLs
        for m in re.finditer(r"https?://[^\s\]\)\"']+", text):
            _add(m.group(), "url")

        # Email addresses
        for m in re.finditer(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,}", text):
            _add(m.group(), "email")

        # Monetary amounts ($, €, £, ¥ + number)
        for m in re.finditer(r"[$€£¥]\s?\d[\d,]*(?:\.\d{1,2})?", text):
            _add(m.group(), "price")
        for m in re.finditer(
            r"\d[\d,]*(?:\.\d{1,2})?\s?(?:dollars?|euros?|pounds?|USD|EUR|GBP)",
            text,
            re.IGNORECASE,
        ):
            _add(m.group(), "price")

        # Dates (YYYY-MM-DD, MM/DD/YYYY, Month DD YYYY, DD Month YYYY)
        date_patterns = [
            r"\d{4}-\d{2}-\d{2}",
            r"\d{1,2}/\d{1,2}/\d{2,4}",
            r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?",
            r"\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{4})?",
        ]
        for pat in date_patterns:
            for m in re.finditer(pat, text, re.IGNORECASE):
                _add(m.group(), "date")

        # Time (HH:MM or HH:MM:SS)
        for m in re.finditer(r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?\b", text):
            _add(m.group(), "time")

        # Measurements (numbers with units)
        unit_pattern = r"\d+(?:\.\d+)?\s*(?:kg|g|lb|oz|km|m|cm|mm|mi|ft|in|mph|km/h|Hz|MHz|GHz|GB|MB|KB|TB|ms|s|min|hr|hours?|days?|weeks?|months?|years?|percent|%|\%)"
        for m in re.finditer(unit_pattern, text, re.IGNORECASE):
            _add(m.group(), "measurement")

        # Proper nouns: capitalized words not at sentence start, or multi-word sequences
        # Exclude sentence-initial words and common English words
        common_words = {
            "the",
            "a",
            "an",
            "i",
            "you",
            "he",
            "she",
            "it",
            "we",
            "they",
            "this",
            "that",
            "these",
            "those",
            "my",
            "your",
            "his",
            "her",
            "its",
            "our",
            "their",
            "what",
            "which",
            "who",
            "when",
            "where",
            "why",
            "how",
            "and",
            "but",
            "or",
            "nor",
            "for",
            "yet",
            "so",
            "if",
            "then",
            "else",
            "because",
            "although",
            "while",
            "since",
            "about",
            "above",
            "after",
            "before",
            "between",
            "into",
            "through",
            "during",
            "without",
            "within",
            "along",
            "across",
            "behind",
            "below",
            "down",
            "up",
            "out",
            "off",
            "over",
            "under",
            "again",
            "further",
            "once",
            "here",
            "there",
            "all",
            "each",
            "every",
            "both",
            "few",
            "more",
            "most",
            "other",
            "some",
            "such",
            "no",
            "not",
            "only",
            "own",
            "same",
            "than",
            "too",
            "very",
            "just",
            "can",
            "will",
            "should",
            "could",
            "would",
            "may",
            "might",
            "shall",
            "must",
            "do",
            "does",
            "did",
            "has",
            "have",
            "had",
            "is",
            "am",
            "are",
            "was",
            "were",
            "be",
            "been",
            "being",
            "yes",
            "ok",
            "okay",
            "sure",
            "well",
            "please",
            "thanks",
            "right",
            "new",
            "like",
            "also",
            "get",
            "got",
            "let",
            "make",
            "see",
            "look",
            "use",
            "using",
            "used",
            "want",
            "need",
            "going",
            "go",
            "come",
            "think",
            "know",
            "say",
            "said",
            "tell",
            "give",
            "take",
            "many",
            "much",
            "still",
            "even",
            "hi",
            "hello",
            "hey",
            "sorry",
            "good",
            "great",
            "nice",
        }
        # Match capitalized words that are NOT preceded by sentence-start punctuation
        for m in re.finditer(
            r"(?<![.!?]\s)(?<!^[A-Z])(?<![.!?]\s)([A-Z][a-z]{1,})", text
        ):
            word = m.group(1)
            if word.lower() not in common_words and len(word) > 2:
                _add(word, "proper_noun")

        # Multi-word proper noun sequences (e.g., "New York", "John Smith")
        for m in re.finditer(r"(?<![.!?]\s)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)", text):
            phrase = m.group(1)
            words = phrase.split()
            if all(w.lower() not in common_words for w in words):
                _add(phrase, "proper_noun")

        logger.debug(
            "Extracted %d entities from text (%d chars)", len(entities), len(text)
        )
        return entities

    # ── entity CRUD ───────────────────────────────────────────────────────

    async def update_entity(self, session_id: str, entity: dict[str, str]) -> None:
        """Store or update an entity in Redis."""
        redis = await self._connect()
        name = entity["name"]
        key = self._entity_key(session_id, name)
        index_key = self._index_key(session_id)

        now = datetime.now(timezone.utc).isoformat()

        # Check if entity already exists
        existing = await redis.hgetall(key)
        if existing:
            mentions = int(existing.get("mentions", 0)) + 1
            existing["mentions"] = str(mentions)
            existing["last_mentioned"] = now
            # Append new context
            existing["last_context"] = entity.get("context", "")
            await redis.hset(key, mapping=existing)
        else:
            data = {
                "name": name,
                "type": entity.get("type", "unknown"),
                "context": entity.get("context", ""),
                "last_context": entity.get("context", ""),
                "mentions": "1",
                "first_mentioned": now,
                "last_mentioned": now,
            }
            await redis.hset(key, mapping=data)

        # Add to index set for fast retrieval
        await redis.sadd(index_key, name)

        # Set TTL to match session TTL
        settings = get_settings()
        await redis.expire(key, settings.memory_ttl_seconds)
        await redis.expire(index_key, settings.memory_ttl_seconds)

    async def get_entities(
        self, session_id: str, entity_type: str | None = None
    ) -> list[dict[str, str]]:
        """Retrieve all entities for a session, optionally filtered by type."""
        redis = await self._connect()
        index_key = self._index_key(session_id)
        names = await redis.smembers(index_key)

        entities: list[dict[str, str]] = []
        for name in names:
            key = self._entity_key(session_id, name)
            data = await redis.hgetall(key)
            if not data:
                continue
            if entity_type and data.get("type") != entity_type:
                continue
            entities.append(data)

        # Sort by mention count descending
        entities.sort(key=lambda e: int(e.get("mentions", 0)), reverse=True)
        return entities

    async def get_entity_context(self, session_id: str, query: str) -> str:
        """Find entities relevant to the query and return formatted context."""
        redis = await self._connect()
        index_key = self._index_key(session_id)
        names = await redis.smembers(index_key)

        query_lower = query.lower()
        relevant: list[dict[str, str]] = []

        for name in names:
            key = self._entity_key(session_id, name)
            data = await redis.hgetall(key)
            if not data:
                continue

            # Match if entity name or context appears in query
            entity_name = data.get("name", "").lower()
            context = data.get("context", "").lower()
            if (
                entity_name in query_lower
                or query_lower in context
                or any(
                    word in entity_name for word in query_lower.split() if len(word) > 3
                )
            ):
                relevant.append(data)

        if not relevant:
            return ""

        relevant.sort(key=lambda e: int(e.get("mentions", 0)), reverse=True)
        lines = []
        for e in relevant[:10]:
            lines.append(
                f"- {e['name']} ({e['type']}): mentioned {e['mentions']} time(s), "
                f"last context: {e.get('last_context', e.get('context', 'N/A'))}"
            )

        return "## Entities\n" + "\n".join(lines)

    async def clear_session(self, session_id: str) -> None:
        """Remove all entities for a session."""
        redis = await self._connect()
        index_key = self._index_key(session_id)
        names = await redis.smembers(index_key)

        keys_to_delete = [self._entity_key(session_id, n) for n in names]
        keys_to_delete.append(index_key)

        if keys_to_delete:
            await redis.delete(*keys_to_delete)

        logger.info("Cleared entity memory for session %s", session_id)
