from __future__ import annotations

import pytest
import respx
from httpx import Response

from app.models import Activity
from app.strava.sync import sync_activities


@pytest.mark.asyncio
@respx.mock
async def test_sync_upserts_activities(db_session, athlete):
    respx.get("https://www.strava.com/api/v3/athlete/activities").mock(
        side_effect=[
            Response(
                200,
                json=[
                    {
                        "id": 1,
                        "type": "Run",
                        "start_date": "2026-05-30T07:00:00Z",
                        "distance": 10000,
                        "moving_time": 3000,
                        "average_heartrate": 145,
                        "average_speed": 3.3,
                        "suffer_score": 50,
                    }
                ],
            ),
            Response(200, json=[]),
        ]
    )

    n = await sync_activities(db_session, athlete)
    assert n == 1

    a = db_session.get(Activity, 1)
    assert a is not None
    assert a.type == "Run"
    assert a.distance_m == 10000
    assert a.moving_time_s == 3000
