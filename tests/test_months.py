from datetime import UTC, datetime

from stridelog import services
from stridelog.web import month_chart


def months_on(app, days, *when):
    with app.app_context():
        return services.last_months(days, datetime(*when, 12, tzinfo=UTC))


def day(date, steps):
    return {"date": date, "steps": steps}


def test_six_months_oldest_first_across_a_new_year(app):
    months = months_on(app, [], 2027, 2, 10)
    assert [m["month"] for m in months] == [
        "2026-09",
        "2026-10",
        "2026-11",
        "2026-12",
        "2027-01",
        "2027-02",
    ]
    assert all(m["average_steps"] == 0 for m in months)


def test_current_month_is_averaged_up_to_today(app):
    month = months_on(app, [day("2026-11-01", 5000)], 2026, 11, 10)[-1]
    assert month["days"] == 10
    assert month["average_steps"] == 500


def test_past_month_uses_its_full_length(app):
    days = [day("2028-02-01", 1450), day("2028-02-29", 1450)]
    february = months_on(app, days, 2028, 3, 5)[-2]
    assert february["days"] == 29  # leap year
    assert february["average_steps"] == 100


def test_days_outside_the_range_are_ignored(app):
    days = [day("2026-05-31", 999), day("2026-11-11", 999)]
    months = months_on(app, days, 2026, 11, 10)
    assert sum(m["total_steps"] for m in months) == 0


def test_month_uses_local_date(app):
    # 23:30 UTC on 30 June is already July in London.
    with app.app_context():
        now = datetime(2026, 6, 30, 23, 30, tzinfo=UTC)
        assert services.last_months([], now)[-1]["month"] == "2026-07"


def test_month_chart_labels_and_scale(app):
    chart = month_chart(months_on(app, [day("2026-11-01", 160_000)], 2026, 11, 10))
    latest = chart["bars"][-1]
    assert latest["label"] == "Nov"
    assert latest["title"] == "November 2026"
    assert latest["height"] == 100
    assert chart["goal_height"] == 50


def test_api_and_dashboard(client):
    assert len(client.get("/api/months").get_json()["months"]) == 6
    page = client.get("/").get_data(as_text=True)
    months = page.split("Last 6 months")[1].split("</section>")[0]
    assert months.count('class="column"') == 6
