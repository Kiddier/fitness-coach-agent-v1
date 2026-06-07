from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Activity, Athlete
from app.strava.client import StravaClient


async def sync_activities(db: Session, athlete: Athlete, lookback_days: int = 90) -> int:
    """Pull new activities since the most recent stored one (or `lookback_days` ago).

    Returns count of upserted rows.
    """
    if athlete.token is None:
        raise RuntimeError("Athlete has no OAuth token; cannot sync.")

    last_dt = db.scalar(
        select(func.max(Activity.start_date)).where(Activity.athlete_id == athlete.id)
    )
    after_dt = (datetime.utcnow() - _td_days(lookback_days)) if last_dt is None else last_dt
    after_epoch = int(after_dt.replace(tzinfo=timezone.utc).timestamp())

    client = StravaClient(db, athlete.token)
    upserted = 0
    page = 1
    while True:
        batch = await client.list_activities(after_epoch=after_epoch, page=page)
        if not batch:
            break
        for raw in batch:
            _upsert(db, athlete.id, raw)
            upserted += 1
        if len(batch) < 200:
            break
        page += 1
    db.commit()
    return upserted


def _upsert(db: Session, athlete_id: int, raw: dict) -> None:
    existing = db.get(Activity, raw["id"])
    start = raw.get("start_date")
    start_dt = (
        datetime.fromisoformat(start.replace("Z", "+00:00")).replace(tzinfo=None)
        if start
        else datetime.utcnow()
    )
    fields = {
        "athlete_id": athlete_id,
        "type": raw.get("type", "Workout"),
        "start_date": start_dt,
        "distance_m": float(raw.get("distance") or 0.0),
        "moving_time_s": int(raw.get("moving_time") or 0),
        "average_heartrate": raw.get("average_heartrate"),
        "average_speed": raw.get("average_speed"),
        "suffer_score": raw.get("suffer_score"),
        "raw_json": raw,
    }
    if existing is None:
        db.add(Activity(id=raw["id"], **fields))
    else:
        for k, v in fields.items():
            setattr(existing, k, v)


def _td_days(n: int):
    from datetime import timedelta
    return timedelta(days=n)
