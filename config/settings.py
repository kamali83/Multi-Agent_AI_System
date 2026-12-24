"""Central configuration for the Multi-Agent AI System.

All environment-dependent settings are loaded here via pydantic-settings.
Create a .env file at the project root (see .env.example).
"""

from __future__ import annotations

import os
from enum import Enum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    AZURE = "azure"


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    """Application-wide settings loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM ──────────────────────────────────────────────────────────────
    llm_provider: LLMProvider = Field(default=LLMProvider.OPENAI)
    openai_api_key: str = Field(default="")
    openai_model: str = Field(default="gpt-4o-mini")
    anthropic_api_key: str = Field(default="")
    anthropic_model: str = Field(default="claude-sonnet-4-20250514")
    azure_api_key: str = Field(default="")
    azure_endpoint: str = Field(default="")
    azure_deployment: str = Field(default="")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1)

    # ── Embeddings ───────────────────────────────────────────────────────
    embedding_model: str = Field(default="text-embedding-3-small")

    # ── Redis ────────────────────────────────────────────────────────────
    redis_url: str = Field(default="redis://localhost:6379/0")
    memory_ttl_seconds: int = Field(default=3600, ge=60, le=2_592_000)
    memory_history_max_messages: int = Field(default=20, ge=2, le=100)

    # ── FAISS ────────────────────────────────────────────────────────────
    faiss_index_path: str = Field(default="./data/faiss_index")
    faiss_dimension: int = Field(default=1536)
    local_faiss_index_path: str = Field(default="./data/local_faiss_index")
    local_faiss_dimension: int = Field(default=768, ge=1, le=8192)
    compat_faiss_index_path: str = Field(default="./data/compat_faiss_index")

    # ── Search ────────────────────────────────────────────────────────────
    tavily_api_key: str = Field(default="")

    # ── API ──────────────────────────────────────────────────────────────
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    cors_origins: list[str] = Field(default=["http://localhost:3000", "http://127.0.0.1:3000"])

    # ── Logging ──────────────────────────────────────────────────────────
    log_level: LogLevel = Field(default=LogLevel.INFO)

    # ── Agent limits ─────────────────────────────────────────────────────
    agent_timeout_seconds: int = Field(default=120, ge=1, le=1800)
    max_concurrent_runs: int = Field(default=4, ge=1, le=64)

    # ── Auth ─────────────────────────────────────────────────────────────
    api_keys: str = Field(default="")

    # ── Rate Limiting ────────────────────────────────────────────────────
    rate_limit_rpm: int = Field(default=60, ge=1, le=100_000)

    # ── LangSmith Observability ──────────────────────────────────────────
    langsmith_api_key: str = Field(default="")
    langsmith_project: str = Field(default="multi-agent-system")
    langsmith_tracing: bool = Field(default=False)

    # ── RAG ──────────────────────────────────────────────────────────────
    chunk_size: int = Field(default=1000, ge=100, le=5000)
    chunk_overlap: int = Field(default=200, ge=0, le=1000)

    # ── Reflection Loop ──────────────────────────────────────────────────
    max_reflection_rounds: int = Field(default=3, ge=1, le=10)
    quality_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    enable_critic: bool = Field(default=True)


@lru_cache
def get_settings() -> Settings:
    """Cached singleton so every import shares the same config instance."""
    return Settings()
