from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Activity, Athlete

RUN_TYPES = ("Run", "TrailRun", "VirtualRun")


@dataclass
class LoadSummary:
    days_active: int
    total_hours: float
    total_km: float
    longest_session_min: int
    hard_sessions: int  # heuristic: avg HR > 150 OR suffer_score > 80
    avg_hr: float | None


def recent_activities(db: Session, athlete: Athlete, days: int = 28) -> list[Activity]:
    cutoff = datetime.utcnow() - timedelta(days=days)
    return list(
        db.scalars(
            select(Activity)
            .where(Activity.athlete_id == athlete.id, Activity.start_date >= cutoff)
            .order_by(Activity.start_date.desc())
        )
    )


def summarize(activities: list[Activity]) -> LoadSummary:
    if not activities:
        return LoadSummary(0, 0.0, 0.0, 0, 0, None)
    total_s = sum(a.moving_time_s for a in activities)
    total_m = sum(a.distance_m for a in activities)
    longest_s = max(a.moving_time_s for a in activities)
    hr_values = [a.average_heartrate for a in activities if a.average_heartrate]
    avg_hr = round(sum(hr_values) / len(hr_values), 1) if hr_values else None
    hard = sum(
        1
        for a in activities
        if (a.average_heartrate or 0) > 150 or (a.suffer_score or 0) > 80
    )
    return LoadSummary(
        days_active=len({a.start_date.date() for a in activities}),
        total_hours=round(total_s / 3600, 1),
        total_km=round(total_m / 1000, 1),
        longest_session_min=longest_s // 60,
        hard_sessions=hard,
        avg_hr=avg_hr,
    )


@dataclass
class RunBucket:
    distance_km: float
    time_hours: float
    activity_count: int


@dataclass
class RunStats:
    ytd: RunBucket
    last_4_weeks: RunBucket
    all_time: RunBucket


def _bucket(db: Session, athlete: Athlete, since: datetime | None) -> RunBucket:
    q = select(
        func.coalesce(func.sum(Activity.distance_m), 0.0),
        func.coalesce(func.sum(Activity.moving_time_s), 0),
        func.count(Activity.id),
    ).where(Activity.athlete_id == athlete.id, Activity.type.in_(RUN_TYPES))
    if since is not None:
        q = q.where(Activity.start_date >= since)
    dist_m, time_s, count = db.execute(q).one()
    return RunBucket(
        distance_km=round((dist_m or 0) / 1000, 1),
        time_hours=round((time_s or 0) / 3600, 1),
        activity_count=int(count or 0),
    )


def run_stats(db: Session, athlete: Athlete) -> RunStats:
    now = datetime.utcnow()
    ytd_start = datetime(date.today().year, 1, 1)
    return RunStats(
        ytd=_bucket(db, athlete, ytd_start),
        last_4_weeks=_bucket(db, athlete, now - timedelta(days=28)),
        all_time=_bucket(db, athlete, None),
    )


def recent_runs(db: Session, athlete: Athlete, n: int = 5) -> list[Activity]:
    return list(
        db.scalars(
            select(Activity)
            .where(Activity.athlete_id == athlete.id, Activity.type.in_(RUN_TYPES))
            .order_by(Activity.start_date.desc())
            .limit(n)
        )
    )


def format_activity_line(a: Activity) -> str:
    pace_or_speed = ""
    if a.average_speed and a.type.lower() in {"run", "trailrun"}:
        # m/s -> min/km
        if a.average_speed > 0:
            min_per_km = (1000 / a.average_speed) / 60
            pace_or_speed = f", {int(min_per_km)}:{int((min_per_km % 1) * 60):02d}/km"
    elif a.average_speed:
        pace_or_speed = f", {a.average_speed * 3.6:.1f} km/h"
    hr = f", HR {int(a.average_heartrate)}" if a.average_heartrate else ""
    return (
        f"{a.start_date.date()} {a.type} "
        f"{a.distance_m / 1000:.1f}km {a.moving_time_s // 60}min{pace_or_speed}{hr}"
    )
