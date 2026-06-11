"""API key authentication for the Multi-Agent AI System."""

from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from config.settings import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    """Validate API key from X-API-Key header.
    If no API_KEYS configured, skip validation (development mode).
    """
    settings = get_settings()
    if not settings.api_keys:
        return "dev-mode"  # no auth required

    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")

    if api_key not in settings.api_keys:
        raise HTTPException(status_code=403, detail="Invalid API key")

    return api_key
