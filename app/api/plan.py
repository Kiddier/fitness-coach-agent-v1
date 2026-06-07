from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.coach import planner
from app.coach import profile as profile_svc
from app.db import get_db

log = logging.getLogger(__name__)

router = APIRouter(prefix="/plan", tags=["plan"])

DbDep = Annotated[Session, Depends(get_db)]


@router.post("/regenerate")
async def regenerate(db: DbDep) -> RedirectResponse:
    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        raise HTTPException(404, "Connect Strava first.")
    try:
        planner.generate_week(db, athlete)
    except Exception as e:
        log.exception("Plan generation failed")
        raise HTTPException(502, f"Plan generation failed: {type(e).__name__}: {e}") from e
    return RedirectResponse("/", status_code=303)


@router.post("/adjust")
async def adjust(db: DbDep) -> RedirectResponse:
    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        raise HTTPException(404, "Connect Strava first.")
    try:
        planner.adjust_today(db, athlete)
    except Exception as e:
        log.exception("Plan adjustment failed")
        raise HTTPException(502, f"Plan adjustment failed: {type(e).__name__}: {e}") from e
    return RedirectResponse("/", status_code=303)
