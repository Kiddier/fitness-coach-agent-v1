from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.api import activities, auth, plan, profile
from app.config import get_settings
from app.scheduler import start_scheduler, stop_scheduler
from app.web import routes as web_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Fitness Coach Agent", lifespan=lifespan)
    app.add_middleware(SessionMiddleware, secret_key=settings.session_secret)
    app.include_router(auth.router)
    app.include_router(profile.router)
    app.include_router(plan.router)
    app.include_router(activities.router)
    app.include_router(web_routes.router)
    return app


app = create_app()
