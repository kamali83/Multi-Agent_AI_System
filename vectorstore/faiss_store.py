"""FAISS-backed vector store for semantic search (RAG).

This module wraps a FAISS index and provides:
- add_documents  — embed and store text chunks
- similarity_search — query the index and return top-k results
- persist / load — save and reload the index to/from disk
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from config.settings import get_settings

logger = logging.getLogger(__name__)


class FAISSVectorStore:
    """Lightweight FAISS vector store with OpenAI embeddings."""

    def __init__(
        self,
        index_path: str | None = None,
        dimension: int | None = None,
    ) -> None:
        settings = get_settings()
        self._index_path = Path(index_path or settings.faiss_index_path)
        self._dimension = dimension or settings.faiss_dimension
        self._index: faiss.IndexFlatIP | None = None
        self._documents: list[dict[str, Any]] = []
        self._embedding_client: Any = None

    # ── embedding client ─────────────────────────────────────────────────
    def _get_embedding_client(self) -> Any:
        if self._embedding_client is None:
            from openai import AsyncOpenAI

            settings = get_settings()
            self._embedding_client = AsyncOpenAI(api_key=settings.openai_api_key)
        return self._embedding_client

    async def _embed(self, texts: list[str]) -> np.ndarray:
        """Get embeddings from OpenAI and return as numpy array."""
        client = self._get_embedding_client()
        settings = get_settings()
        response = await client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
        )
        vectors = [item.embedding for item in response.data]
        return np.array(vectors, dtype=np.float32)

    # ── index management ─────────────────────────────────────────────────
    def _ensure_index(self) -> faiss.IndexFlatIP:
        if self._index is None:
            self._index = faiss.IndexFlatIP(self._dimension)
        return self._index

    # ── public API ───────────────────────────────────────────────────────
    async def add_documents(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
    ) -> int:
        """Embed and add documents to the index. Returns number of docs added."""
        if not texts:
            return 0

        vectors = await self._embed(texts)
        # Normalise for cosine similarity with inner product
        faiss.normalize_L2(vectors)

        index = self._ensure_index()
        index.add(vectors)

        for i, text in enumerate(texts):
            meta = metadatas[i] if metadatas and i < len(metadatas) else {}
            self._documents.append({"text": text, "metadata": meta})

        logger.info(
            "Added %d documents to FAISS index (total: %d)", len(texts), index.ntotal
        )
        return len(texts)

    async def similarity_search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        """Return the top-k most similar documents to the query."""
        index = self._ensure_index()
        if index.ntotal == 0:
            return []

        query_vec = await self._embed([query])
        faiss.normalize_L2(query_vec)

        k = min(k, index.ntotal)
        scores, indices = index.search(query_vec, k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self._documents):
                continue
            doc = self._documents[idx]
            results.append(
                {
                    "text": doc["text"],
                    "metadata": doc["metadata"],
                    "score": float(score),
                }
            )
        return results

    # ── persistence ──────────────────────────────────────────────────────
    def persist(self) -> None:
        """Save index and document store to disk."""
        self._index_path.mkdir(parents=True, exist_ok=True)
        if self._index is not None:
            faiss.write_index(self._index, str(self._index_path / "index.faiss"))
        meta_path = self._index_path / "documents.json"
        meta_path.write_text(json.dumps(self._documents, ensure_ascii=False))
        logger.info("Persisted FAISS index to %s", self._index_path)

    def load(self) -> bool:
        """Load index and documents from disk. Returns True if loaded."""
        index_file = self._index_path / "index.faiss"
        meta_file = self._index_path / "documents.json"
        if not index_file.exists():
            return False
        self._index = faiss.read_index(str(index_file))
        if meta_file.exists():
            self._documents = json.loads(meta_file.read_text())
        logger.info(
            "Loaded FAISS index from %s (%d docs)", self._index_path, self._index.ntotal
        )
        return True

    @property
    def doc_count(self) -> int:
        return len(self._documents)
