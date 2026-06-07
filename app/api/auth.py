from __future__ import annotations

import secrets
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Athlete, OAuthToken
from app.strava import oauth

router = APIRouter(prefix="/strava", tags=["auth"])

DbDep = Annotated[Session, Depends(get_db)]


@router.get("/connect")
async def connect(request: Request) -> RedirectResponse:
    state = secrets.token_urlsafe(16)
    request.session["oauth_state"] = state
    return RedirectResponse(oauth.authorize_url(state))


@router.get("/callback")
async def callback(
    request: Request,
    db: DbDep,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
) -> RedirectResponse:
    if error:
        raise HTTPException(400, f"Strava error: {error}")
    if not code or state != request.session.get("oauth_state"):
        raise HTTPException(400, "Invalid OAuth callback (state mismatch).")

    payload = await oauth.exchange_code(code)
    strava_athlete = payload["athlete"]
    sa_id = int(strava_athlete["id"])

    athlete = db.query(Athlete).filter_by(strava_athlete_id=sa_id).one_or_none()
    firstname = strava_athlete.get("firstname") or None
    lastname = strava_athlete.get("lastname") or None
    full_name = f"{firstname or ''} {lastname or ''}".strip() or None
    weight = strava_athlete.get("weight")
    if athlete is None:
        athlete = Athlete(
            strava_athlete_id=sa_id,
            name=full_name,
            firstname=firstname,
            lastname=lastname,
            city=strava_athlete.get("city") or None,
            country=strava_athlete.get("country") or None,
            sex=strava_athlete.get("sex") or None,
            weight_kg=float(weight) if weight else None,
        )
        db.add(athlete)
        db.flush()
    else:
        # Refresh profile fields each connect; Strava is the source of truth.
        athlete.name = full_name or athlete.name
        athlete.firstname = firstname or athlete.firstname
        athlete.lastname = lastname or athlete.lastname
        athlete.city = strava_athlete.get("city") or athlete.city
        athlete.country = strava_athlete.get("country") or athlete.country
        athlete.sex = strava_athlete.get("sex") or athlete.sex
        if weight:
            athlete.weight_kg = float(weight)

    if athlete.token is None:
        athlete.token = OAuthToken(
            athlete_id=athlete.id,
            access_token=payload["access_token"],
            refresh_token=payload["refresh_token"],
            expires_at=oauth.expires_at_from(payload["expires_at"]),
        )
    else:
        athlete.token.access_token = payload["access_token"]
        athlete.token.refresh_token = payload["refresh_token"]
        athlete.token.expires_at = oauth.expires_at_from(payload["expires_at"])

    db.commit()
    request.session["athlete_id"] = athlete.id
    request.session.pop("oauth_state", None)
    return RedirectResponse("/", status_code=303)
