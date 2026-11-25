"""
VestiAI API v1 - Decart Realtime Client Token Endpoint
Mints short-lived client tokens for @decartai/sdk (lucy-2.6) without exposing DECART_API_KEY.
"""
import logging
import httpx
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional

from app.core.config import settings

router = APIRouter(prefix="/realtime", tags=["realtime"])
logger = logging.getLogger("vestiai.realtime")

DECART_CLIENT_TOKENS_URL = "https://api.decart.ai/v1/client/tokens"


class RealtimeTokenRequest(BaseModel):
    expires_in: int = Field(300, ge=1, le=3600)
    allowed_models: Optional[List[str]] = Field(
        default_factory=lambda: ["lucy-2.6", "lucy-vton-3.6"]
    )


@router.post("/token")
async def create_realtime_token(payload: Optional[RealtimeTokenRequest] = None):
    """
    Create a short-lived Decart client token for browser WebRTC streaming (lucy-2.6).
    Never exposes the permanent server DECART_API_KEY to the client.
    """
    if not settings.decart_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DECART_API_KEY is not configured on the server. Add it to .env to enable Live Mirror.",
        )

    req = payload or RealtimeTokenRequest()
    body = {
        "expiresIn": req.expires_in,
        "allowedModels": req.allowed_models or ["lucy-2.6"],
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            response = await client.post(
                DECART_CLIENT_TOKENS_URL,
                headers={
                    "x-api-key": settings.DECART_API_KEY,
                    "Content-Type": "application/json",
                },
                json=body,
            )
        except httpx.RequestError as exc:
            logger.error("Failed connecting to Decart tokens endpoint: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to reach Decart token service",
            )

    if response.status_code not in (200, 201):
        logger.error("Decart token creation failed (%d): %s", response.status_code, response.text[:300])
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Decart token service returned {response.status_code}",
        )

    data = response.json()
    api_key = data.get("apiKey") or data.get("token")
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unexpected response from Decart token service",
        )

    return {
        "apiKey": api_key,
        "expiresAt": data.get("expiresAt"),
    }
