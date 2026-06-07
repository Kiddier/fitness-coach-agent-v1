from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

from app.coach import planner
from app.models import Plan


def _fake_payload(start: date) -> dict:
    return {
        "days": [
            {
                "date": (start + timedelta(days=i)).isoformat(),
                "session_type": ["easy", "easy", "tempo", "rest", "easy", "long", "rest"][i],
                "description": "Session description.",
                "target_duration_min": 45,
            }
            for i in range(7)
        ]
    }


def test_generate_week_persists_seven_days(db_session, athlete):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    with patch("app.coach.planner.generate_json", return_value=_fake_payload(monday)):
        plan = planner.generate_week(db_session, athlete, monday)

    assert plan.week_start == monday
    assert len(plan.days) == 7
    assert plan.days[0].session_type == "easy"
    assert plan.days[3].session_type == "rest"


def test_regenerate_replaces_previous_plan(db_session, athlete):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    with patch("app.coach.planner.generate_json", return_value=_fake_payload(monday)):
        planner.generate_week(db_session, athlete, monday)
        planner.generate_week(db_session, athlete, monday)

    plans = db_session.query(Plan).filter_by(athlete_id=athlete.id, week_start=monday).all()
    assert len(plans) == 1
