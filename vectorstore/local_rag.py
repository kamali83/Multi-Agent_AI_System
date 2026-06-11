"""Local RAG pipeline using Ollama embeddings (no OpenAI, no API keys).

Replaces the OpenAI-embedding-based FAISS store with a fully local
embedding pipeline using Ollama's nomic-embed-text model.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from config.ollama_config import OllamaClient

logger = logging.getLogger(__name__)


class LocalFAISSStore:
    """FAISS vector store using Ollama local embeddings."""

    def __init__(
        self,
        index_path: str = "./data/local_faiss_index",
        dimension: int = 768,
    ) -> None:
        self._index_path = Path(index_path)
        self._dimension = dimension
        self._index: faiss.IndexFlatIP | None = None
        self._documents: list[dict[str, Any]] = []
        self._ollama: OllamaClient | None = None

    async def _get_ollama(self) -> OllamaClient:
        if self._ollama is None:
            self._ollama = OllamaClient()
        return self._ollama

    async def _embed(self, texts: list[str]) -> np.ndarray:
        """Get embeddings from Ollama."""
        client = await self._get_ollama()
        embeddings = await client.embed(texts)
        return np.array(embeddings, dtype=np.float32)

    def _ensure_index(self) -> faiss.IndexFlatIP:
        if self._index is None:
            self._index = faiss.IndexFlatIP(self._dimension)
        return self._index

    async def add_documents(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]] | None = None,
    ) -> int:
        if not texts:
            return 0
        vectors = await self._embed(texts)
        faiss.normalize_L2(vectors)
        index = self._ensure_index()
        index.add(vectors)
        for i, text in enumerate(texts):
            meta = metadatas[i] if metadatas and i < len(metadatas) else {}
            self._documents.append({"text": text, "metadata": meta})
        logger.info(
            "Added %d docs to local FAISS (total: %d)", len(texts), index.ntotal
        )
        return len(texts)

    async def similarity_search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        index = self._ensure_index()
        if index.ntotal == 0:
            return []
        query_vec = await self._embed([query])
        faiss.normalize_L2(query_vec)
        k = min(k, index.ntotal)
        scores, indices = index.search(query_vec, k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if 0 <= idx < len(self._documents):
                doc = self._documents[idx]
                results.append(
                    {
                        "text": doc["text"],
                        "metadata": doc["metadata"],
                        "score": float(score),
                    }
                )
        return results

    def persist(self) -> None:
        self._index_path.mkdir(parents=True, exist_ok=True)
        if self._index is not None:
            faiss.write_index(self._index, str(self._index_path / "index.faiss"))
        (self._index_path / "documents.json").write_text(
            json.dumps(self._documents, ensure_ascii=False)
        )
        logger.info("Persisted local FAISS to %s", self._index_path)

    def load(self) -> bool:
        index_file = self._index_path / "index.faiss"
        if not index_file.exists():
            return False
        self._index = faiss.read_index(str(index_file))
        meta_file = self._index_path / "documents.json"
        if meta_file.exists():
            self._documents = json.loads(meta_file.read_text())
        logger.info("Loaded local FAISS (%d docs)", self._index.ntotal)
        return True

    @property
    def doc_count(self) -> int:
        return len(self._documents)


class LocalRAGPipeline:
    """Full local RAG: ingest → chunk → embed (Ollama) → retrieve → format."""

    def __init__(self, store: LocalFAISSStore | None = None) -> None:
        self._store = store or LocalFAISSStore()
        self._chunk_size = 1000
        self._chunk_overlap = 200

    def _chunk_text(self, text: str) -> list[str]:
        """Simple recursive chunking."""
        text = text.strip()
        if len(text) <= self._chunk_size:
            return [text] if text else []

        chunks = []
        separators = ["\n\n", "\n", ". ", " "]
        for sep in separators:
            parts = text.split(sep)
            if len(parts) > 1:
                current = ""
                for part in parts:
                    candidate = current + sep + part if current else part
                    if len(candidate) > self._chunk_size and current:
                        chunks.append(current)
                        current = part
                    else:
                        current = candidate
                if current:
                    chunks.append(current)
                break

        # Add overlap
        if len(chunks) > 1 and self._chunk_overlap > 0:
            overlapped = [chunks[0]]
            for i in range(1, len(chunks)):
                prefix = overlapped[-1][-self._chunk_overlap :]
                overlapped.append(prefix + chunks[i])
            chunks = overlapped

        return [c.strip() for c in chunks if c.strip()]

    async def ingest_file(self, file_path: str, metadata: dict | None = None) -> int:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = path.suffix.lower()
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            text = "\n\n".join(p.extract_text() or "" for p in reader.pages)
        elif ext == ".docx":
            from docx import Document

            doc = Document(str(path))
            text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
        else:
            text = path.read_text(encoding="utf-8")

        meta = dict(metadata) if metadata else {}
        meta["source"] = str(path)
        return await self.ingest_text(text, meta)

    async def ingest_text(self, text: str, metadata: dict | None = None) -> int:
        chunks = self._chunk_text(text)
        if not chunks:
            return 0
        metas = [
            {**metadata, "chunk_index": i} if metadata else {"chunk_index": i}
            for i in range(len(chunks))
        ]
        return await self._store.add_documents(chunks, metas)

    async def search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        return await self._store.similarity_search(query, k)

    async def retrieve_and_format(self, query: str, k: int = 5) -> str:
        results = await self.search(query, k)
        if not results:
            return ""
        parts = []
        for i, doc in enumerate(results, 1):
            source = doc.get("metadata", {}).get("source", "unknown")
            parts.append(f"[Source {i}: {source}]\n{doc['text']}")
        return "\n\n---\n\n".join(parts)

    @property
    def doc_count(self) -> int:
        return self._store.doc_count
