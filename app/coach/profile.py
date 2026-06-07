from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Athlete


def get_only_athlete(db: Session) -> Athlete | None:
    """Single-user app: return the one athlete row, or None if not yet connected."""
    return db.scalar(select(Athlete).limit(1))


def update_profile(
    db: Session,
    athlete: Athlete,
    *,
    weekly_hours_target: float,
    weekly_sessions_target: int,
    preferred_rest_days: list[str],
    notes: str,
) -> Athlete:
    athlete.weekly_hours_target = weekly_hours_target
    athlete.weekly_sessions_target = weekly_sessions_target
    athlete.preferred_rest_days = preferred_rest_days
    athlete.notes = notes
    db.add(athlete)
    db.commit()
    db.refresh(athlete)
    return athlete
