from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import get_settings

AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
SCOPES = "read,activity:read_all"


def authorize_url(state: str) -> str:
    s = get_settings()
    params = {
        "client_id": s.strava_client_id,
        "response_type": "code",
        "redirect_uri": s.strava_redirect_uri,
        "approval_prompt": "force",
        "scope": SCOPES,
        "state": state,
    }
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


async def exchange_code(code: str) -> dict[str, Any]:
    s = get_settings()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            TOKEN_URL,
            data={
                "client_id": s.strava_client_id,
                "client_secret": s.strava_client_secret,
                "code": code,
                "grant_type": "authorization_code",
            },
        )
        resp.raise_for_status()
        return resp.json()


async def refresh_token(refresh: str) -> dict[str, Any]:
    s = get_settings()
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            TOKEN_URL,
            data={
                "client_id": s.strava_client_id,
                "client_secret": s.strava_client_secret,
                "grant_type": "refresh_token",
                "refresh_token": refresh,
            },
        )
        resp.raise_for_status()
        return resp.json()


def expires_at_from(expires_at_epoch: int) -> datetime:
    return datetime.fromtimestamp(expires_at_epoch, tz=timezone.utc).replace(tzinfo=None)
