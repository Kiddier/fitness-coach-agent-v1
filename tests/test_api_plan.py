from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app


def _override_db(session):
    def _gen():
        yield session
    return _gen


def test_index_redirects_to_connect_when_no_athlete(db_session):
    app.dependency_overrides[get_db] = _override_db(db_session)
    try:
        client = TestClient(app)
        resp = client.get("/", follow_redirects=False)
        assert resp.status_code == 200
        assert "Connect with Strava" in resp.text
    finally:
        app.dependency_overrides.clear()


def test_dashboard_renders_after_plan_generated(db_session, athlete):
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    fake = {
        "days": [
            {
                "date": (monday + timedelta(days=i)).isoformat(),
                "session_type": "easy",
                "description": "Easy aerobic 45min.",
                "target_duration_min": 45,
            }
            for i in range(7)
        ]
    }
    app.dependency_overrides[get_db] = _override_db(db_session)
    try:
        with patch("app.coach.planner.generate_json", return_value=fake):
            client = TestClient(app)
            resp = client.post("/plan/regenerate", follow_redirects=False)
            assert resp.status_code == 303
            resp = client.get("/")
            assert resp.status_code == 200
            assert "Easy aerobic 45min." in resp.text
    finally:
        app.dependency_overrides.clear()
