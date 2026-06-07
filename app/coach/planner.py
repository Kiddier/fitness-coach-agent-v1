from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.coach import analyzer
from app.llm import prompts
from app.llm.client import generate_json
from app.models import Activity, Athlete, Plan, PlanDay


def _profile_block(a: Athlete) -> str:
    return json.dumps(
        {
            "weekly_hours_target": a.weekly_hours_target,
            "weekly_sessions_target": a.weekly_sessions_target,
            "preferred_rest_days": a.preferred_rest_days,
            "notes": a.notes,
        },
        indent=2,
    )


def _week_start(d: date | None = None) -> date:
    d = d or date.today()
    return d - timedelta(days=d.weekday())  # Monday


def _delete_week(db: Session, athlete_id: int, week_start: date) -> None:
    """ORM-style delete so PlanDay rows cascade via the relationship.
    SQLite doesn't enforce FK CASCADE at DBAPI level by default, and
    Core-level `delete(Plan)` skips the SQLAlchemy ORM cascade hooks."""
    plans = db.scalars(
        select(Plan).where(Plan.athlete_id == athlete_id, Plan.week_start == week_start)
    ).all()
    for p in plans:
        db.delete(p)
    db.commit()


def _persist(db: Session, athlete: Athlete, week_start: date, payload: dict[str, Any]) -> Plan:
    """Persist the LLM payload to a fresh Plan + 7 PlanDays.

    We assign dates ourselves Monday → Sunday from `week_start` and only
    take session_type/description/etc from the LLM. This guarantees the
    dashboard's day-of-week alignment regardless of what the model emits
    in the `date` field.
    """
    _delete_week(db, athlete.id, week_start)
    plan = Plan(athlete_id=athlete.id, week_start=week_start, model_response=payload)
    db.add(plan)
    db.flush()
    raw_days = payload.get("days", [])
    for i in range(7):
        raw = raw_days[i] if i < len(raw_days) else {}
        plan.days.append(
            PlanDay(
                date=week_start + timedelta(days=i),
                session_type=raw.get("session_type", "easy"),
                description=raw.get("description", ""),
                purpose=raw.get("purpose", ""),
                pacing=raw.get("pacing", ""),
                target_duration_min=raw.get("target_duration_min"),
                target_distance_km=raw.get("target_distance_km"),
                notes=raw.get("notes", ""),
                status="planned",
                adjusted_at=datetime.utcnow() if raw.get("adjusted") else None,
            )
        )
    db.commit()
    db.refresh(plan)
    return plan


def generate_week(db: Session, athlete: Athlete, week_start: date | None = None) -> Plan:
    ws = _week_start(week_start)
    activities = analyzer.recent_activities(db, athlete, days=28)
    summary = analyzer.summarize(activities)
    user_msg = prompts.WEEKLY_GENERATION_USER.format(
        week_start=ws.isoformat(),
        week_start_dow=ws.strftime("%A"),
        profile=_profile_block(athlete),
        recent_summary=json.dumps(asdict(summary), indent=2),
        recent_activities="\n".join(analyzer.format_activity_line(a) for a in activities[:20]) or "(none)",
        weekly_hours_target=athlete.weekly_hours_target,
        weekly_sessions_target=athlete.weekly_sessions_target,
        preferred_rest_days=", ".join(athlete.preferred_rest_days) or "none",
        notes=athlete.notes or "(none)",
    )
    payload = generate_json(prompts.SYSTEM, user_msg, prompts.PLAN_SCHEMA)
    return _persist(db, athlete, ws, payload)


def adjust_today(db: Session, athlete: Athlete) -> Plan | None:
    today = date.today()
    ws = _week_start(today)
    plan = db.scalar(select(Plan).where(Plan.athlete_id == athlete.id, Plan.week_start == ws))
    if plan is None:
        return generate_week(db, athlete, ws)

    yesterday = today - timedelta(days=1)
    yesterday_planned = next((d for d in plan.days if d.date == yesterday), None)
    yesterday_actual = db.scalar(
        select(Activity)
        .where(
            Activity.athlete_id == athlete.id,
            Activity.start_date >= datetime.combine(yesterday, datetime.min.time()),
            Activity.start_date < datetime.combine(today, datetime.min.time()),
        )
        .order_by(Activity.moving_time_s.desc())
        .limit(1)
    )
    activities = analyzer.recent_activities(db, athlete, days=7)
    load = analyzer.summarize(activities)

    if _should_force_easy(yesterday_planned, yesterday_actual, load):
        return _force_easy_today(db, plan, today)

    user_msg = prompts.DAILY_ADJUSTMENT_USER.format(
        today=today.isoformat(),
        today_dow=today.strftime("%A"),
        current_plan=json.dumps(
            [
                {
                    "date": d.date.isoformat(),
                    "session_type": d.session_type,
                    "description": d.description,
                    "target_duration_min": d.target_duration_min,
                    "status": d.status,
                }
                for d in plan.days
            ],
            indent=2,
        ),
        yesterday=yesterday.isoformat(),
        yesterday_planned=(
            f"{yesterday_planned.session_type} {yesterday_planned.target_duration_min}min — "
            f"{yesterday_planned.description}"
            if yesterday_planned
            else "(no plan)"
        ),
        yesterday_actual=(
            analyzer.format_activity_line(yesterday_actual) if yesterday_actual else "(none — skipped)"
        ),
        recent_load=json.dumps(asdict(load), indent=2),
    )
    payload = generate_json(prompts.SYSTEM, user_msg, prompts.PLAN_SCHEMA)
    return _persist(db, athlete, ws, payload)


# ---- code-side guardrails ----


def _should_force_easy(planned: PlanDay | None, actual: Activity | None, load: analyzer.LoadSummary) -> bool:
    if load.hard_sessions >= 3:
        return True
    if planned and actual and planned.target_duration_min:
        actual_min = actual.moving_time_s / 60
        if actual_min > planned.target_duration_min * 1.5:
            return True
    return False


def _force_easy_today(db: Session, plan: Plan, today: date) -> Plan:
    for d in plan.days:
        if d.date == today:
            if d.session_type not in {"rest", "easy"}:
                d.session_type = "easy"
                d.description = "Easy aerobic — recovery-focused. Conversational pace only."
                d.target_duration_min = min(d.target_duration_min or 40, 40)
                d.target_distance_km = None
                d.adjusted_at = datetime.utcnow()
                d.status = "modified"
            db.add(d)
    db.commit()
    db.refresh(plan)
    return plan
