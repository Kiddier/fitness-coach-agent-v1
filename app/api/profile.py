from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.coach import profile as profile_svc
from app.db import get_db

router = APIRouter(prefix="/profile", tags=["profile"])

DbDep = Annotated[Session, Depends(get_db)]


@router.post("")
async def update(
    db: DbDep,
    weekly_hours_target: Annotated[float, Form()],
    weekly_sessions_target: Annotated[int, Form()],
    preferred_rest_days: Annotated[Optional[list[str]], Form()] = None,
    notes: Annotated[str, Form()] = "",
) -> RedirectResponse:
    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        raise HTTPException(404, "No athlete connected yet.")
    profile_svc.update_profile(
        db,
        athlete,
        weekly_hours_target=weekly_hours_target,
        weekly_sessions_target=weekly_sessions_target,
        preferred_rest_days=list(preferred_rest_days or []),
        notes=notes,
    )
    return RedirectResponse("/", status_code=303)
