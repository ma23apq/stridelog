from datetime import UTC, datetime

import pytest

from stridelog import services
from stridelog.web import week_chart

from .helpers import gpx_bytes, straight_walk


def import_walk(client):
    # A short walk on 1 June 2026.
    client.post(
        "/api/import",
        data=gpx_bytes(straight_walk()),
        content_type="application/gpx+xml",
    )


def week_on(app, day):
    with app.app_context():
        now = datetime(2026, 6, day, 12, tzinfo=UTC)
        return services.last_week(services.daily_summary(), now)


def test_empty_week_has_seven_zero_days_in_order(app):
    week = week_on(app, 7)
    assert [d["date"] for d in week] == [f"2026-06-0{n}" for n in range(1, 8)]
    assert all(d["steps"] == 0 and not d["goal_met"] for d in week)


@pytest.mark.parametrize(("today", "included"), [(1, True), (7, True), (8, False)])
def test_week_covers_today_and_six_days_before(app, client, today, included):
    import_walk(client)
    assert any(d["steps"] for d in week_on(app, today)) is included


def test_week_ends_on_local_date(app):
    with app.app_context():
        late = datetime(2026, 6, 1, 23, 30, tzinfo=UTC)
        assert services.last_week([], late)[-1]["date"] == "2026-06-02"


def test_week_api(client):
    days = client.get("/api/week").get_json()["days"]
    assert len(days) == 7
    assert days[-1]["step_goal"] == 8000


def make_week(*steps):
    return [
        {"date": f"2026-06-0{i + 1}", "steps": s} | services.goal_progress(s, 1000)
        for i, s in enumerate(steps)
    ]


def test_chart_scales_to_goal_when_all_days_are_below_it():
    chart = week_chart(make_week(0, 0, 500, 0, 0, 0, 250))
    assert chart["goal_height"] == 100
    assert [b["height"] for b in chart["bars"]] == [0, 0, 50, 0, 0, 0, 25]
    assert [b["show_value"] for b in chart["bars"]] == [0, 0, 1, 0, 0, 0, 1]


def test_chart_scales_to_best_day_above_goal():
    chart = week_chart(make_week(4000, 1000, 0, 0, 0, 0, 0))
    assert chart["goal_height"] == 25
    assert chart["bars"][0]["height"] == 100
    assert chart["days_met"] == 2
    assert chart["total"] == 5000


def test_empty_chart_labels_only_today():
    chart = week_chart(make_week(0, 0, 0, 0, 0, 0, 0))
    assert [b["show_value"] for b in chart["bars"]] == [0, 0, 0, 0, 0, 0, 1]


def test_dashboard_shows_chart(client):
    page = client.get("/").get_data(as_text=True)
    assert "Last 7 days" in page
    week = page.split("Last 7 days")[1].split("</section>")[0]
    assert week.count('class="column"') == 7
