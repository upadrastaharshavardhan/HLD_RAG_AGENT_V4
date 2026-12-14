import secrets
from typing import Optional

from fastapi import Header, HTTPException

from backend.app.core.config import settings


async def require_api_key(x_api_key: Optional[str] = Header(default=None)):
    """No-op when API_KEY is unset; otherwise requires a matching X-API-Key header."""
    if not settings.api_key:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
