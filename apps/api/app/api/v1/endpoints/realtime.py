"""
VestiAI API v1 - Decart Client API Token Endpoint (OpenAPI 3.2.0 Compliant)
Implements POST /v1/client/tokens integration for ephemeral browser/SDK tokens.
"""
import logging
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.config import settings

router = APIRouter(prefix="/realtime", tags=["realtime"])
logger = logging.getLogger("vestiai.realtime")

DECART_CLIENT_TOKENS_URL = "https://api.decart.ai/v1/client/tokens"
DEFAULT_MAX_SESSION_DURATION = 300


class RealtimeConstraints(BaseModel):
    maxSessionDuration: Optional[int] = Field(
        default=DEFAULT_MAX_SESSION_DURATION,
        ge=1,
        le=3600,
    )


class TokenConstraints(BaseModel):
    realtime: Optional[RealtimeConstraints] = Field(default_factory=RealtimeConstraints)


class ClientTokenRequest(BaseModel):
    expiresIn: Optional[int] = Field(default=300, ge=1, le=3600)
    allowedModels: Optional[List[str]] = Field(
        default_factory=lambda: ["lucy-2.6", "lucy-vton-3.6"],
        max_length=20,
    )
    allowedOrigins: Optional[List[str]] = Field(default=None, max_length=20)
    constraints: Optional[TokenConstraints] = Field(default_factory=TokenConstraints)
    metadata: Optional[Dict[str, Any]] = None


class ClientTokenResponse(BaseModel):
    apiKey: str
    expiresAt: str
    permissions: Optional[Dict[str, Any]] = None
    constraints: Optional[Dict[str, Any]] = None


@router.post("/token", response_model=ClientTokenResponse)
async def create_realtime_token(
    request: Request,
    payload: Optional[ClientTokenRequest] = None,
):
    """
    Create an ephemeral API token for client sessions via Decart `/v1/client/tokens`.
    Maps upstream 401/403/422 responses and attaches origin + session duration limits.
    """
    if not settings.decart_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DECART_API_KEY is not configured on the server. Add it to .env to enable Live Mirror.",
        )

    req = payload or ClientTokenRequest()

    # Scope allowedOrigins to request Origin if present, otherwise settings.FRONTEND_URL
    origins = req.allowedOrigins
    if origins is None:
        origin_header = request.headers.get("origin")
        if origin_header and origin_header.startswith(("http://", "https://")):
            origins = [origin_header]
        elif settings.FRONTEND_URL:
            origins = [settings.FRONTEND_URL]

    body: Dict[str, Any] = {
        "expiresIn": req.expiresIn if req.expiresIn is not None else 300,
        "allowedModels": req.allowedModels if req.allowedModels is not None else ["lucy-2.6", "lucy-vton-3.6"],
    }
    if origins:
        body["allowedOrigins"] = origins[:20]
    if req.constraints is not None:
        body["constraints"] = req.constraints.model_dump(exclude_none=True)
    if req.metadata is not None:
        body["metadata"] = req.metadata
    else:
        body["metadata"] = {"app": "vestiai"}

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
                detail="Unable to reach Decart Client API",
            )

    if response.status_code == 401:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Decart API key was rejected (401: No or invalid API key provided).",
        )
    if response.status_code == 403:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create a client token from a client token (403). Use a server master DECART_API_KEY.",
        )
    if response.status_code == 422:
        try:
            detail = response.json().get("detail", "Decart token validation error")
        except ValueError:
            detail = response.text[:240] or "Decart token validation error"
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
        )
    if response.status_code != 200:
        logger.error("Decart token creation failed (%d): %s", response.status_code, response.text[:300])
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Decart Client API returned status {response.status_code}",
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Decart Client API returned invalid JSON response",
        ) from exc
    return ClientTokenResponse(
        apiKey=data["apiKey"],
        expiresAt=data["expiresAt"],
        permissions=data.get("permissions"),
        constraints=data.get("constraints"),
    )
