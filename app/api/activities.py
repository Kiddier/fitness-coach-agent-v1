from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.coach import profile as profile_svc
from app.db import get_db
from app.strava.sync import sync_activities

router = APIRouter(tags=["activities"])

DbDep = Annotated[Session, Depends(get_db)]


@router.post("/sync")
async def sync(db: DbDep) -> RedirectResponse:
    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        raise HTTPException(404, "Connect Strava first.")
    await sync_activities(db, athlete)
    return RedirectResponse("/", status_code=303)
