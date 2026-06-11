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
        _shared_client = httpx.AsyncClient(timeout=180.0)
    return _shared_client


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
        settings = get_ollama_settings()
        embed_model = model or settings.ollama_embedding_model
        client = await _get_http_client()

        embeddings: list[list[float]] = []
        for text in texts:
            resp = await client.post(
                f"{self._base_url}/api/embeddings",
                json={"model": embed_model, "prompt": text},
            )
            resp.raise_for_status()
            embeddings.append(resp.json().get("embedding", []))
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

    async def close(self) -> None:
        """No-op — shared client stays alive for reuse."""
        pass
