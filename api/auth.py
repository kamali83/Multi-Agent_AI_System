import os
import hashlib
import json

from fastapi import Header, HTTPException

from config.settings import get_settings


def _configured_keys() -> set[str]:
    """Read API keys from configuration without embedding credentials in code."""
    raw = os.getenv("API_KEYS")
    value = (raw if raw is not None else get_settings().api_keys).strip()
    if not value or value.lower() in {"[]", "null", "none"}:
        return set()
    if value.startswith("["):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return set()
        if not isinstance(parsed, list) or not all(
            isinstance(key, str) for key in parsed
        ):
            return set()
        return {key.strip() for key in parsed if key.strip()}
    return {key.strip() for key in value.split(",") if key.strip()}


def auth_configured() -> bool:
    return bool(_configured_keys())


def verify_api_key(x_api_key: str | None = Header(default=None)) -> str:
    valid_keys = _configured_keys()
    if not valid_keys:
        raise HTTPException(status_code=503, detail="API authentication is not configured")
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API key")
    if x_api_key not in valid_keys:
        raise HTTPException(status_code=403, detail="Invalid API key")
    return hashlib.sha256(x_api_key.encode("utf-8")).hexdigest()[:20]
