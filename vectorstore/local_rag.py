"""Local RAG pipeline using Ollama embeddings (no OpenAI, no API keys).

Replaces the OpenAI-embedding-based FAISS store with a fully local
embedding pipeline using Ollama's nomic-embed-text model.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

import faiss
import numpy as np

from config.ollama_config import OllamaClient
from config.settings import get_settings

logger = logging.getLogger(__name__)

# FAISS otherwise sizes its OpenMP pool from the host CPU count. In containers
# and small API workers that can create hundreds of threads for tiny indexes.
faiss.omp_set_num_threads(1)


class LocalFAISSStore:
    """FAISS vector store using Ollama local embeddings."""

    def __init__(
        self,
        index_path: str | None = None,
        dimension: int | None = None,
    ) -> None:
        settings = get_settings()
        self._index_path = Path(
            settings.local_faiss_index_path if index_path is None else index_path
        )
        self._dimension = (
            settings.local_faiss_dimension if dimension is None else dimension
        )
        if self._dimension < 1:
            raise ValueError("FAISS dimension must be positive")
        self._index: faiss.IndexFlatIP | None = None
        self._documents: list[dict[str, Any]] = []
        self._ollama: OllamaClient | None = None
        self._state_lock = threading.RLock()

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
        if (
            vectors.ndim != 2
            or vectors.shape != (len(texts), self._dimension)
            or not np.isfinite(vectors).all()
        ):
            raise ValueError(
                f"Embedding shape must be ({len(texts)}, {self._dimension})"
            )
        faiss.normalize_L2(vectors)
        with self._state_lock:
            index = self._ensure_index()
            index.add(vectors)
            for i, text in enumerate(texts):
                meta = metadatas[i] if metadatas and i < len(metadatas) else {}
                self._documents.append({"text": text, "metadata": meta})
            total = index.ntotal
        logger.info(
            "Added %d docs to local FAISS (total: %d)", len(texts), total
        )
        return len(texts)

    async def similarity_search(self, query: str, k: int = 5) -> list[dict[str, Any]]:
        with self._state_lock:
            if self._ensure_index().ntotal == 0:
                return []
        query_vec = await self._embed([query])
        if query_vec.shape != (1, self._dimension) or not np.isfinite(query_vec).all():
            raise ValueError(f"Query embedding must have dimension {self._dimension}")
        faiss.normalize_L2(query_vec)
        with self._state_lock:
            index = self._ensure_index()
            if index.ntotal == 0:
                return []
            k = min(max(1, k), index.ntotal, 50)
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
        with self._state_lock:
            index = self._index
            documents = json.dumps(self._documents, ensure_ascii=False)
            if index is not None:
                index_tmp = self._index_path / "index.faiss.tmp"
                faiss.write_index(index, str(index_tmp))
                os.replace(index_tmp, self._index_path / "index.faiss")
            docs_tmp = self._index_path / "documents.json.tmp"
            docs_tmp.write_text(documents, encoding="utf-8")
            os.replace(docs_tmp, self._index_path / "documents.json")
        logger.info("Persisted local FAISS to %s", self._index_path)

    def load(self) -> bool:
        index_file = self._index_path / "index.faiss"
        if not index_file.exists():
            return False
        index = faiss.read_index(str(index_file))
        if index.d != self._dimension:
            raise ValueError(f"Index dimension {index.d} != configured {self._dimension}")
        meta_file = self._index_path / "documents.json"
        if not meta_file.exists():
            raise ValueError("FAISS index is missing its document metadata")
        documents = json.loads(meta_file.read_text(encoding="utf-8"))
        if not isinstance(documents, list) or len(documents) != index.ntotal:
            raise ValueError("FAISS index and document metadata are inconsistent")
        with self._state_lock:
            self._index = index
            self._documents = documents
        logger.info("Loaded local FAISS (%d docs)", index.ntotal)
        return True

    @property
    def doc_count(self) -> int:
        with self._state_lock:
            return len(self._documents)


class LocalRAGPipeline:
    """Full local RAG: ingest → chunk → embed (Ollama) → retrieve → format."""

    def __init__(self, store: LocalFAISSStore | None = None) -> None:
        self._store = store or LocalFAISSStore()
        settings = get_settings()
        if settings.chunk_overlap >= settings.chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        self._chunk_size = settings.chunk_size
        self._chunk_overlap = settings.chunk_overlap

    def load(self) -> bool:
        """Load a persisted store, falling back to an empty index if corrupt."""
        try:
            return self._store.load()
        except Exception:
            logger.exception("Persisted vector store is invalid; starting empty")
            return False

    def _chunk_text(self, text: str) -> list[str]:
        """Simple recursive chunking."""
        text = text.strip()
        if not text:
            return []
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + self._chunk_size, len(text))
            if end < len(text):
                boundary = max(
                    text.rfind(separator, start + self._chunk_size // 2, end)
                    for separator in ("\n\n", "\n", ". ", " ")
                )
                if boundary > start:
                    end = boundary
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= len(text):
                break
            start = max(start + 1, end - self._chunk_overlap)
        return chunks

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
        if len(text) > 2_000_000:
            raise ValueError("Ingest text exceeds the 2 MB limit")
        if metadata is not None:
            if len(json.dumps(metadata, ensure_ascii=False)) > 16_000:
                raise ValueError("Ingest metadata exceeds the 16 KB limit")
        chunks = self._chunk_text(text)
        if not chunks:
            return 0
        metas = [
            {**metadata, "chunk_index": i} if metadata else {"chunk_index": i}
            for i in range(len(chunks))
        ]
        count = await self._store.add_documents(chunks, metas)
        # FAISS index serialization can hang when invoked from a worker thread
        # after OpenMP initialization. The write is atomic and bounded to one
        # ingest request, so persist on the owning event loop for reliability.
        self._store.persist()
        return count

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
