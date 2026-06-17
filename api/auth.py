from fastapi import Header, HTTPException

# temporary in-memory keys (production later → DB)
VALID_API_KEYS = {
    "dev-key-123": "developer",
    "admin-key-456": "admin"
}


def verify_api_key(x_api_key: str = Header(None)):
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API key")

    if x_api_key not in VALID_API_KEYS:
        raise HTTPException(status_code=403, detail="Invalid API key")

    return VALID_API_KEYS[x_api_key]
