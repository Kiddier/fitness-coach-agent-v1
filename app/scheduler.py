from __future__ import annotations

import asyncio
import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.coach import planner
from app.coach import profile as profile_svc
from app.config import get_settings
from app.db import SessionLocal
from app.strava.sync import sync_activities

log = logging.getLogger("scheduler")
_scheduler: AsyncIOScheduler | None = None


async def daily_job() -> None:
    """Sync Strava, then adjust today's plan. Runs every morning."""
    db = SessionLocal()
    try:
        athlete = profile_svc.get_only_athlete(db)
        if athlete is None or athlete.token is None:
            log.info("No connected athlete; skipping daily job.")
            return
        try:
            n = await sync_activities(db, athlete)
            log.info("Synced %s activities.", n)
        except Exception as e:
            log.exception("Strava sync failed: %s", e)
        try:
            planner.adjust_today(db, athlete)
            log.info("Daily plan adjustment done.")
        except Exception as e:
            log.exception("Plan adjustment failed: %s", e)
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    tz = ZoneInfo(get_settings().timezone)
    _scheduler = AsyncIOScheduler(timezone=tz)
    _scheduler.add_job(daily_job, CronTrigger(hour=6, minute=0, timezone=tz), id="daily")
    _scheduler.start()
    log.info("Scheduler started (daily 06:00 %s).", tz)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None


def run_once() -> None:
    """Manually invoke the daily job (for testing)."""
    asyncio.run(daily_job())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_once()
