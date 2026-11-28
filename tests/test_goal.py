from datetime import UTC, datetime

import pytest

from stridelog import services

from .helpers import gpx_bytes, straight_walk

GPX = "application/gpx+xml"


def set_goal(client, value):
    return client.put("/api/goal", json={"daily_steps": value})


def import_walk(client):
    # 70 m at the default height of 170 cm, on 1 June 2026.
    client.post("/api/import", data=gpx_bytes(straight_walk()), content_type=GPX)


def test_default_goal(client):
    assert client.get("/api/goal").get_json() == {"daily_steps": 8000}


def test_change_goal(client):
    assert set_goal(client, 12000).status_code == 200
    assert client.get("/api/goal").get_json() == {"daily_steps": 12000}


@pytest.mark.parametrize("value", [None, 0, 99, 100_001, 500.5, "many", True])
def test_invalid_goal_is_rejected(client, value):
    assert set_goal(client, value).status_code == 400
    assert client.get("/api/goal").get_json() == {"daily_steps": 8000}


@pytest.mark.parametrize(
    ("steps", "percent", "met"),
    [(0, 0, False), (999, 99, False), (1000, 100, True), (2500, 250, True)],
)
def test_goal_progress(steps, percent, met):
    progress = services.goal_progress(steps, 1000)
    assert progress["goal_percent"] == percent
    assert progress["goal_met"] is met


def test_summary_includes_progress(client):
    set_goal(client, 100)
    import_walk(client)
    day = client.get("/api/summary").get_json()["days"][0]
    assert day["step_goal"] == 100
    assert day["goal_percent"] == day["steps"]
    assert day["goal_met"] is False


@pytest.mark.parametrize(
    ("now", "date", "has_steps"),
    [
        (datetime(2026, 6, 1, 12, tzinfo=UTC), "2026-06-01", True),
        (datetime(2026, 6, 2, 12, tzinfo=UTC), "2026-06-02", False),
        # 23:30 UTC is already the next day in London during summer time.
        (datetime(2026, 6, 1, 23, 30, tzinfo=UTC), "2026-06-02", False),
    ],
)
def test_today_uses_local_date(app, client, now, date, has_steps):
    import_walk(client)
    with app.app_context():
        today = services.today_progress(services.daily_summary(), now)
    assert today["date"] == date
    assert (today["steps"] > 0) is has_steps


def test_dashboard_shows_goal_and_saves_it(client):
    page = client.get("/").get_data(as_text=True)
    assert "of 8,000 estimated steps (0%)" in page
    token = page.split('name="csrf_token" value="')[1].split('"')[0]
    data = {"csrf_token": token, "daily_steps": "5000"}
    page = client.post("/goal", data=data, follow_redirects=True).data
    assert b"Step goal saved" in page
    assert b"of 5,000 estimated steps" in page
    data["daily_steps"] = "1"
    page = client.post("/goal", data=data, follow_redirects=True).data
    assert b"Step goal not saved" in page


def test_goal_form_needs_token(client):
    assert client.post("/goal", data={"daily_steps": "5000"}).status_code == 400
