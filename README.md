# fitness-coach-agent

A personal AI fitness coach. Pulls workout data from Strava, generates a rolling
7-day endurance plan via Groq (Llama 3.3), and adjusts the upcoming days every morning
based on what was actually done the day before.

**v1 scope:** single-user, Strava-only, FastAPI web app.

## Quick start

Requires Python 3.9+ (tested on 3.9 and 3.12). Uses stdlib `venv` and `pip`.

```bash
git clone <repo> && cd fitness-coach-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

cp .env.example .env
# edit .env and fill in:
#   STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET (from https://www.strava.com/settings/api)
#   GROQ_API_KEY (from https://console.groq.com/keys — free, no card required)
#   SESSION_SECRET (any random string: `python -c "import secrets; print(secrets.token_urlsafe(32))"`)

alembic upgrade head
uvicorn app.main:app --reload
```

Open http://localhost:8000 → connect Strava → fill profile → generate plan.

## Strava app setup

1. Go to https://www.strava.com/settings/api
2. Create an app. Set **Authorization Callback Domain** to `localhost` for dev.
3. Copy `Client ID` and `Client Secret` into `.env`.

## Architecture

```
app/
├── main.py              # FastAPI app factory
├── config.py            # env-driven settings
├── db.py                # SQLAlchemy engine/session
├── models.py            # ORM: Athlete, OAuthToken, Activity, Plan, PlanDay
├── strava/              # OAuth + activity sync
├── llm/                 # Groq wrapper + prompt templates
├── coach/               # planner, analyzer, profile
├── api/                 # JSON endpoints
├── web/                 # Jinja templates + HTML routes
└── scheduler.py         # APScheduler daily job
```

## Tests

```bash
pytest
ruff check .
mypy app
```

External services (Strava, Groq) are mocked.

## Deployment (Fly.io free tier)

```bash
fly launch --no-deploy   # uses included fly.toml
fly secrets set \
  STRAVA_CLIENT_ID=… STRAVA_CLIENT_SECRET=… \
  GROQ_API_KEY=… SESSION_SECRET=…
fly volumes create coach_data --size 1 --region <your region>
fly deploy
```

After deploy, update the **Authorization Callback Domain** in the Strava app
settings to your `<app>.fly.dev` hostname.

## Roadmap (out of scope for v1)

- Sleep / HRV from Oura, Whoop, Garmin (`coach/analyzer.py` is the seam)
- Race-specific periodization
- Multi-user auth
- Push notifications
