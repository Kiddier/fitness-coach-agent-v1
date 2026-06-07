from __future__ import annotations

import os
from datetime import datetime, timedelta

# Ensure settings load deterministic test values BEFORE app imports.
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SESSION_SECRET", "test-secret")
os.environ.setdefault("STRAVA_CLIENT_ID", "test-client-id")
os.environ.setdefault("STRAVA_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("GROQ_API_KEY", "test-groq")
os.environ.setdefault("TIMEZONE", "UTC")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import db as app_db
from app.db import Base
from app.models import Athlete, OAuthToken


@pytest.fixture
def db_session(monkeypatch):
    # StaticPool keeps a single shared connection so all queries hit
    # the same in-memory database; without it each pool slot would be
    # its own fresh `:memory:` SQLite and the tables wouldn't exist.
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    monkeypatch.setattr(app_db, "engine", engine)
    monkeypatch.setattr(app_db, "SessionLocal", Session)
    s = Session()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def athlete(db_session):
    a = Athlete(strava_athlete_id=42, name="Test Athlete", weekly_hours_target=5.0, weekly_sessions_target=4)
    db_session.add(a)
    db_session.flush()
    a.token = OAuthToken(
        athlete_id=a.id,
        access_token="acc",
        refresh_token="ref",
        expires_at=datetime.utcnow() + timedelta(hours=1),
    )
    db_session.commit()
    return a
