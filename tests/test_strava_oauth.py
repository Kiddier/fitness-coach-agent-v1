from app.strava import oauth


def test_authorize_url_contains_required_params():
    url = oauth.authorize_url(state="abc123")
    assert "client_id=test-client-id" in url
    assert "response_type=code" in url
    assert "scope=read%2Cactivity%3Aread_all" in url
    assert "state=abc123" in url
