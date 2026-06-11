"""Production-grade RAG (Retrieval-Augmented Generation) pipeline.

Orchestrates the full RAG flow:
  1. Document loading (PDF, TXT, MD, DOCX)
  2. Recursive text chunking
  3. Embedding via FAISSVectorStore
  4. Hybrid retrieval (semantic + BM25 keyword)
  5. Cross-encoder style re-ranking
  6. Context assembly for LLM consumption
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
import string
from pathlib import Path
from typing import Any

from vectorstore.faiss_store import FAISSVectorStore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Text chunking — recursive splitter (no langchain dependency)
# ---------------------------------------------------------------------------

_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]


def _normalize_text(text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph boundaries."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse runs of blank lines into double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> list[str]:
    """Recursively split *text* into chunks of at most *chunk_size* characters.

    Algorithm:
      1. Walk through ``_SEPARATORS`` in order; split on the first separator
         that still produces chunks <= *chunk_size*.
      2. If any chunk is still too large, recurse with the next separator.
      3. Finally join adjacent chunks with *chunk_overlap*.
    """
    text = _normalize_text(text)
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    return _recursive_split(text, chunk_size, chunk_overlap, separator_index=0)


def _recursive_split(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    separator_index: int,
) -> list[str]:
    """Core recursive splitter."""
    if len(text) <= chunk_size:
        return [text]

    sep = _SEPARATORS[min(separator_index, len(_SEPARATORS) - 1)]

    # ── split by separator ────────────────────────────────────────────
    if sep:
        parts = text.split(sep)
    else:
        # last resort: hard character split
        parts = [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]
        return _merge_with_overlap(parts, chunk_overlap)

    next_sep_idx = separator_index + 1

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for part in parts:
        piece = part if not sep else (sep + part) if current else part
        piece_len = len(piece)

        if current_len + piece_len > chunk_size and current:
            merged_text = (sep if sep else "").join(current)
            if len(merged_text) > chunk_size:
                chunks.extend(
                    _recursive_split(
                        merged_text, chunk_size, chunk_overlap, next_sep_idx
                    )
                )
            else:
                chunks.append(merged_text)
            current = [part]
            current_len = len(part)
        else:
            if current:
                current.append(part)
                current_len += piece_len
            else:
                current = [part]
                current_len = len(part)

    if current:
        merged_text = (sep if sep else "").join(current)
        if len(merged_text) > chunk_size:
            chunks.extend(
                _recursive_split(merged_text, chunk_size, chunk_overlap, next_sep_idx)
            )
        else:
            chunks.append(merged_text)

    return _merge_with_overlap(
        [c for c in chunks if c.strip()],
        chunk_overlap,
    )


def _merge_with_overlap(chunks: list[str], overlap: int) -> list[str]:
    """Add overlap between consecutive chunks."""
    if overlap <= 0 or len(chunks) <= 1:
        return [c for c in chunks if c.strip()]

    result: list[str] = []
    for i, chunk in enumerate(chunks):
        if i == 0:
            result.append(chunk)
            continue
        # Grab trailing *overlap* chars from the previous chunk
        prefix = result[-1][-overlap:]
        merged = prefix + chunk
        result.append(merged)
    return [c for c in result if c.strip()]


# ---------------------------------------------------------------------------
# BM25 scoring (from scratch)
# ---------------------------------------------------------------------------

_PUNCTUATION = str.maketrans("", "", string.punctuation)


def _tokenize(text: str) -> list[str]:
    """Lowercase, strip punctuation, split on whitespace."""
    return text.lower().translate(_PUNCTUATION).split()


def bm25_score(
    query_terms: list[str],
    document_terms: list[str],
    avg_doc_length: float,
    k1: float = 1.5,
    b: float = 0.75,
) -> float:
    """Compute BM25 relevance score for a single document.

    Parameters
    ----------
    query_terms : list of already-lowered query tokens
    document_terms : list of already-lowered document tokens
    avg_doc_length : average document length (in tokens) across the corpus
    """
    doc_len = len(document_terms)
    if doc_len == 0:
        return 0.0

    # Build term frequency map for the document
    tf_map: dict[str, int] = {}
    for t in document_terms:
        tf_map[t] = tf_map.get(t, 0) + 1

    score = 0.0
    for qt in query_terms:
        tf = tf_map.get(qt, 0)
        if tf == 0:
            continue
        idf = math.log((avg_doc_length + 1) / (tf + 1)) + 1  # simplified IDF
        numerator = tf * (k1 + 1)
        denominator = tf + k1 * (1 - b + b * (doc_len / max(avg_doc_length, 1)))
        score += idf * (numerator / denominator)
    return score


# ---------------------------------------------------------------------------
# Document loaders
# ---------------------------------------------------------------------------


def _load_pdf(path: Path) -> str:
    """Extract text from a PDF using pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _load_docx(path: Path) -> str:
    """Extract text from a DOCX using python-docx."""
    from docx import Document

    doc = Document(str(path))
    return "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _load_text(path: Path) -> str:
    """Read plain text / markdown files."""
    return path.read_text(encoding="utf-8")


_LOADER_MAP: dict[str, Any] = {
    ".pdf": _load_pdf,
    ".txt": _load_text,
    ".md": _load_text,
    ".docx": _load_docx,
}


# ---------------------------------------------------------------------------
# RAGPipeline
# ---------------------------------------------------------------------------


class RAGPipeline:
    """Full RAG pipeline: ingest → chunk → embed → retrieve → rerank → format.

    Parameters
    ----------
    vector_store : FAISSVectorStore, optional
        Pre-configured vector store.  A default one is created if *None*.
    chunk_size : int
        Maximum characters per chunk (default 1000).
    chunk_overlap : int
        Overlap characters between consecutive chunks (default 200).
    """

    def __init__(
        self,
        vector_store: FAISSVectorStore | None = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ) -> None:
        self._store = vector_store or FAISSVectorStore()
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

        # Internal corpus for BM25: list of (tokenized_text, original_text)
        self._corpus_tokens: list[list[str]] = []
        self._avg_doc_length: float = 0.0

    # ── helpers ────────────────────────────────────────────────────────────

    def _update_bm25_stats(self, chunks: list[str]) -> None:
        """Update the BM25 corpus when new chunks are ingested."""
        tokenized = [_tokenize(c) for c in chunks]
        self._corpus_tokens.extend(tokenized)
        total_tokens = sum(len(t) for t in self._corpus_tokens)
        n = len(self._corpus_tokens)
        self._avg_doc_length = total_tokens / max(n, 1)

    def _load_document(self, file_path: Path) -> str:
        """Dispatch to the correct loader based on file extension."""
        ext = file_path.suffix.lower()
        loader = _LOADER_MAP.get(ext)
        if loader is None:
            raise ValueError(
                f"Unsupported file type '{ext}'. Supported: {sorted(_LOADER_MAP)}"
            )
        return loader(file_path)

    # ── public API ─────────────────────────────────────────────────────────

    async def ingest_file(
        self,
        file_path: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Load a file, chunk it, embed, and store.

        Returns the number of chunks added.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info("Loading file: %s", path)
        raw_text = self._load_document(path)

        meta = dict(metadata) if metadata else {}
        meta.setdefault("source", str(path))

        return await self.ingest_text(raw_text, meta)

    async def ingest_text(
        self,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Chunk *text*, embed, and store.

        Returns the number of chunks added.
        """
        chunks = chunk_text(text, self._chunk_size, self._chunk_overlap)
        if not chunks:
            logger.warning("No chunks produced from input text")
            return 0

        metas = [dict(metadata) if metadata else {} for _ in chunks]
        # Add chunk index for traceability
        for i, m in enumerate(metas):
            m.setdefault("chunk_index", i)

        count = await self._store.add_documents(chunks, metas)
        self._update_bm25_stats(chunks)

        logger.info(
            "Ingested %d chunks (chunk_size=%d, overlap=%d)",
            count,
            self._chunk_size,
            self._chunk_overlap,
        )
        return count

    async def search(
        self,
        query: str,
        k: int = 5,
        use_hybrid: bool = True,
    ) -> list[dict[str, Any]]:
        """Search the index and return top-*k* results.

        When *use_hybrid* is ``True`` the results are a fusion of semantic
        search and BM25 keyword scoring via Reciprocal Rank Fusion (RRF).
        When ``False`` only semantic search is used.
        """
        if not use_hybrid:
            return await self._store.similarity_search(query, k)

        # ── semantic results ───────────────────────────────────────────
        semantic_results = await self._store.similarity_search(query, k=max(k * 2, 10))

        # ── BM25 keyword results ───────────────────────────────────────
        query_tokens = _tokenize(query)
        bm25_results = self._bm25_retrieve(query_tokens, top_n=max(k * 2, 10))

        # ── Reciprocal Rank Fusion ─────────────────────────────────────
        fused = self._reciprocal_rank_fusion(semantic_results, bm25_results, rrf_k=60)

        # ── re-rank with query-doc overlap ─────────────────────────────
        reranked = self._rerank(query_tokens, fused)

        return reranked[:k]

    async def retrieve_and_format(
        self,
        query: str,
        k: int = 5,
    ) -> str:
        """Search, re-rank, and return a formatted context string for an LLM."""
        results = await self.search(query, k=k)
        return self._format_context(results)

    # ── internal retrieval ─────────────────────────────────────────────────

    def _bm25_retrieve(
        self,
        query_tokens: list[str],
        top_n: int = 10,
    ) -> list[dict[str, Any]]:
        """Score every document in the corpus with BM25 and return top-*n*."""
        docs = self._store._documents
        if not docs:
            return []

        scores: list[tuple[int, float]] = []
        for idx, tokens in enumerate(self._corpus_tokens):
            s = bm25_score(query_tokens, tokens, self._avg_doc_length)
            scores.append((idx, s))

        scores.sort(key=lambda x: x[1], reverse=True)

        results: list[dict[str, Any]] = []
        for idx, score in scores[:top_n]:
            if idx < len(docs):
                doc = docs[idx]
                results.append(
                    {
                        "text": doc["text"],
                        "metadata": doc["metadata"],
                        "score": float(score),
                    }
                )
        return results

    @staticmethod
    def _reciprocal_rank_fusion(
        semantic: list[dict[str, Any]],
        keyword: list[dict[str, Any]],
        rrf_k: int = 60,
    ) -> list[dict[str, Any]]:
        """Merge two ranked lists using Reciprocal Rank Fusion."""
        score_map: dict[str, float] = {}
        doc_map: dict[str, dict[str, Any]] = {}

        for rank, doc in enumerate(semantic):
            key = doc["text"]
            doc_map[key] = doc
            score_map[key] = score_map.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)

        for rank, doc in enumerate(keyword):
            key = doc["text"]
            doc_map[key] = doc
            score_map[key] = score_map.get(key, 0.0) + 1.0 / (rrf_k + rank + 1)

        fused: list[dict[str, Any]] = []
        for text_key, rrf_score in score_map.items():
            entry = {**doc_map[text_key], "rrf_score": rrf_score}
            fused.append(entry)

        fused.sort(key=lambda x: x["rrf_score"], reverse=True)
        return fused

    @staticmethod
    def _rerank(
        query_tokens: list[str],
        results: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Cross-encoder style re-ranking based on query–document token overlap.

        Computes the Jaccard similarity between query tokens and document
        tokens, then blends it with the existing score.
        """
        query_set = set(query_tokens)
        if not query_set:
            return results

        reranked: list[dict[str, Any]] = []
        for doc in results:
            doc_tokens = set(_tokenize(doc["text"]))
            if not doc_tokens:
                overlap = 0.0
            else:
                overlap = len(query_set & doc_tokens) / len(query_set | doc_tokens)

            base_score = doc.get("rrf_score", doc.get("score", 0.0))
            blended = 0.7 * base_score + 0.3 * overlap
            reranked.append({**doc, "rerank_score": blended})

        reranked.sort(key=lambda x: x["rerank_score"], reverse=True)
        return reranked

    # ── context assembly ───────────────────────────────────────────────────

    @staticmethod
    def _format_context(results: list[dict[str, Any]]) -> str:
        """Format search results into a context string for LLM consumption."""
        if not results:
            return "No relevant context found."

        parts: list[str] = []
        for i, doc in enumerate(results, 1):
            source = doc.get("metadata", {}).get("source", "unknown")
            parts.append(f"[Source {i}: {source}]\n{doc['text']}")

        return "\n\n---\n\n".join(parts)

    @property
    def doc_count(self) -> int:
        """Number of stored documents / chunks."""
        return self._store.doc_count
