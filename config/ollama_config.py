"""Ollama configuration for local LLM (Llama 3) integration.

All models run locally — no API keys, no cloud calls, no cost.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class OllamaSettings(BaseSettings):
    """Ollama-specific settings."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Ollama Server ────────────────────────────────────────────────────
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="llama3")
    ollama_embedding_model: str = Field(default="nomic-embed-text")
    ollama_temperature: float = Field(default=0.7)
    ollama_num_ctx: int = Field(default=4096)

    # ── LangGraph ────────────────────────────────────────────────────────
    langgraph_max_iterations: int = Field(default=10)
    langgraph_recursion_limit: int = Field(default=25)


@lru_cache
def get_ollama_settings() -> OllamaSettings:
    return OllamaSettings()


# Shared global client — created once, reused across all calls
_shared_client: httpx.AsyncClient | None = None


async def _get_http_client() -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.AsyncClient(
            timeout=httpx.Timeout(120.0, connect=5.0),
            limits=httpx.Limits(max_connections=32, max_keepalive_connections=16),
        )
    return _shared_client


async def close_shared_http_client() -> None:
    """Close the process-wide HTTP connection pool during app shutdown."""
    global _shared_client
    client, _shared_client = _shared_client, None
    if client is not None and not client.is_closed:
        await client.aclose()


class OllamaClient:
    """Thin async wrapper around the Ollama REST API."""

    def __init__(self, base_url: str | None = None) -> None:
        settings = get_ollama_settings()
        self._base_url = (base_url or settings.ollama_base_url).rstrip("/")

    async def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        temperature: float | None = None,
        num_ctx: int | None = None,
        format_json: bool = False,
    ) -> dict[str, Any]:
        """Send a chat request to Ollama."""
        settings = get_ollama_settings()
        payload: dict[str, Any] = {
            "model": model or settings.ollama_model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature
                if temperature is not None
                else settings.ollama_temperature,
                "num_ctx": num_ctx or settings.ollama_num_ctx,
            },
        }
        if format_json:
            payload["format"] = "json"

        client = await _get_http_client()
        resp = await client.post(f"{self._base_url}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def generate(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system: str = "",
    ) -> str:
        """Simple text generation."""
        settings = get_ollama_settings()
        payload = {
            "model": model or settings.ollama_model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {
                "temperature": settings.ollama_temperature,
                "num_ctx": settings.ollama_num_ctx,
            },
        }
        client = await _get_http_client()
        resp = await client.post(f"{self._base_url}/api/generate", json=payload)
        resp.raise_for_status()
        return resp.json().get("response", "")

    async def embed(
        self, texts: list[str], *, model: str | None = None
    ) -> list[list[float]]:
        """Get embeddings from Ollama."""
        if not texts:
            return []
        settings = get_ollama_settings()
        embed_model = model or settings.ollama_embedding_model
        client = await _get_http_client()

        embeddings: list[list[float]] = []
        # The batch endpoint reduces round trips considerably for document ingest.
        for offset in range(0, len(texts), 64):
            batch = texts[offset : offset + 64]
            resp = await client.post(
                f"{self._base_url}/api/embed",
                json={"model": embed_model, "input": batch},
            )
            if resp.status_code in (404, 405):
                for text in batch:
                    legacy = await client.post(
                        f"{self._base_url}/api/embeddings",
                        json={"model": embed_model, "prompt": text},
                    )
                    legacy.raise_for_status()
                    embeddings.append(legacy.json().get("embedding", []))
                continue
            resp.raise_for_status()
            batch_embeddings = resp.json().get("embeddings")
            if not isinstance(batch_embeddings, list) or len(batch_embeddings) != len(batch):
                raise ValueError("Ollama returned an invalid embedding batch")
            embeddings.extend(batch_embeddings)
        return embeddings

    async def list_models(self) -> list[str]:
        """List available models."""
        client = await _get_http_client()
        resp = await client.get(f"{self._base_url}/api/tags")
        resp.raise_for_status()
        data = resp.json()
        return [m["name"] for m in data.get("models", [])]

    async def health(self) -> bool:
        """Check if Ollama is running."""
        try:
            client = await _get_http_client()
            resp = await client.get(f"{self._base_url}/api/tags")
            return resp.status_code == 200
        except Exception:
            return False

    async def readiness(self) -> dict[str, Any]:
        """Check the server and both models required by the active pipeline."""
        settings = get_ollama_settings()
        try:
            names = await self.list_models()
        except Exception:
            return {
                "server": False,
                "models": [],
                "llm_model": False,
                "embedding_model": False,
            }

        normalized_names = [name.lower() for name in names]

        def installed(configured: str) -> bool:
            configured = configured.lower()
            return any(
                name == configured or name.startswith(f"{configured}:")
                for name in normalized_names
            )

        return {
            "server": True,
            "models": names,
            "llm_model": installed(settings.ollama_model),
            "embedding_model": installed(settings.ollama_embedding_model),
        }

    async def close(self) -> None:
        """No-op — shared client stays alive for reuse."""
        pass
