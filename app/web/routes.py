from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.coach import analyzer, profile as profile_svc
from app.db import get_db
from app.models import Activity, Plan, PlanDay

router = APIRouter(tags=["web"])

DbDep = Annotated[Session, Depends(get_db)]

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

INTENSITY_COLOR = {
    "rest": "emerald",
    "easy": "sky",
    "long": "indigo",
    "tempo": "amber",
    "intervals": "rose",
    "cross": "violet",
}

INTENSITY_LABEL = {
    "rest": "Rest / recovery",
    "easy": "Easy aerobic",
    "long": "Long run",
    "tempo": "Tempo / threshold",
    "intervals": "Intervals",
    "cross": "Cross-training",
}


def _week_start(d: date | None = None) -> date:
    d = d or date.today()
    return d - timedelta(days=d.weekday())


@router.get("/", response_class=HTMLResponse)
async def index(request: Request, db: DbDep) -> HTMLResponse:
    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        return templates.TemplateResponse(request, "connect.html", {})

    ws = _week_start()
    plan = db.scalar(select(Plan).where(Plan.athlete_id == athlete.id, Plan.week_start == ws))

    today = date.today()
    days = []
    if plan:
        by_date = {d.date: d for d in plan.days}
        for i in range(7):
            day_date = ws + timedelta(days=i)
            d = by_date.get(day_date)
            days.append(
                {
                    "date": day_date,
                    "dow": day_date.strftime("%a"),
                    "is_today": day_date == today,
                    "session": d,
                    "color": INTENSITY_COLOR.get(d.session_type, "zinc") if d else "zinc",
                }
            )

    stats = analyzer.run_stats(db, athlete)
    recent = analyzer.recent_runs(db, athlete, n=5)

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "athlete": athlete,
            "plan": plan,
            "days": days,
            "week_start": ws,
            "today": today,
            "stats": stats,
            "recent_runs": recent,
        },
    )


@router.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request, db: DbDep) -> HTMLResponse:
    athlete = profile_svc.get_only_athlete(db)
    return templates.TemplateResponse(request, "profile.html", {"athlete": athlete})


@router.get("/plan/day/{day_iso}", response_class=HTMLResponse)
async def day_detail(request: Request, day_iso: str, db: DbDep) -> HTMLResponse:
    try:
        day_date = date.fromisoformat(day_iso)
    except ValueError as e:
        raise HTTPException(404, "Invalid date.") from e

    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        return RedirectResponse("/", status_code=303)  # type: ignore[return-value]

    session = db.scalar(
        select(PlanDay)
        .join(Plan)
        .where(Plan.athlete_id == athlete.id, PlanDay.date == day_date)
    )

    activities = list(
        db.scalars(
            select(Activity)
            .where(
                Activity.athlete_id == athlete.id,
                Activity.start_date >= datetime.combine(day_date, datetime.min.time()),
                Activity.start_date < datetime.combine(day_date + timedelta(days=1), datetime.min.time()),
            )
            .order_by(Activity.start_date)
        )
    )

    today = date.today()
    return templates.TemplateResponse(
        request,
        "day.html",
        {
            "athlete": athlete,
            "day_date": day_date,
            "session": session,
            "activities": activities,
            "is_today": day_date == today,
            "is_past": day_date < today,
            "color": INTENSITY_COLOR.get(session.session_type, "zinc") if session else "zinc",
            "intensity_label": INTENSITY_LABEL.get(session.session_type, "—") if session else "—",
            "prev_date": day_date - timedelta(days=1),
            "next_date": day_date + timedelta(days=1),
        },
    )


@router.post("/plan/day/{day_iso}/status")
async def update_day_status(
    day_iso: str,
    db: DbDep,
    status: Annotated[str, Form()],
    notes: Annotated[str, Form()] = "",
) -> RedirectResponse:
    if status not in {"planned", "done", "skipped", "modified"}:
        raise HTTPException(400, "Invalid status.")

    try:
        day_date = date.fromisoformat(day_iso)
    except ValueError as e:
        raise HTTPException(404, "Invalid date.") from e

    athlete = profile_svc.get_only_athlete(db)
    if athlete is None:
        raise HTTPException(404, "No athlete connected.")

    session = db.scalar(
        select(PlanDay)
        .join(Plan)
        .where(Plan.athlete_id == athlete.id, PlanDay.date == day_date)
    )
    if session is None:
        raise HTTPException(404, "No plan for that day.")

    session.status = status
    if notes is not None:
        session.notes = notes
    db.add(session)
    db.commit()
    return RedirectResponse(f"/plan/day/{day_iso}", status_code=303)
