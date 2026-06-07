from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.models import OAuthToken
from app.strava.oauth import expires_at_from, refresh_token

API_BASE = "https://www.strava.com/api/v3"
REFRESH_BUFFER = timedelta(minutes=5)


class StravaClient:
    """Async Strava client with on-demand token refresh and persistence."""

    def __init__(self, db: Session, token: OAuthToken) -> None:
        self._db = db
        self._token = token

    async def _ensure_fresh(self) -> None:
        if self._token.expires_at - REFRESH_BUFFER > datetime.utcnow():
            return
        new = await refresh_token(self._token.refresh_token)
        self._token.access_token = new["access_token"]
        self._token.refresh_token = new["refresh_token"]
        self._token.expires_at = expires_at_from(new["expires_at"])
        self._db.add(self._token)
        self._db.commit()

    async def _get(self, path: str, **params: Any) -> Any:
        await self._ensure_fresh()
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                f"{API_BASE}{path}",
                params={k: v for k, v in params.items() if v is not None},
                headers={"Authorization": f"Bearer {self._token.access_token}"},
            )
            if resp.status_code == 401:
                # Token rejected — force-refresh once and retry.
                self._token.expires_at = datetime.utcnow()
                await self._ensure_fresh()
                resp = await client.get(
                    f"{API_BASE}{path}",
                    params={k: v for k, v in params.items() if v is not None},
                    headers={"Authorization": f"Bearer {self._token.access_token}"},
                )
            resp.raise_for_status()
            return resp.json()

    async def list_activities(self, after_epoch: int | None = None, page: int = 1) -> list[dict[str, Any]]:
        return await self._get("/athlete/activities", after=after_epoch, page=page, per_page=200)

    async def get_athlete(self) -> dict[str, Any]:
        return await self._get("/athlete")
