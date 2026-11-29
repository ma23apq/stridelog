from datetime import timedelta

from stridelog import services
from stridelog.web import record_rows

from .helpers import START, gpx_bytes, straight_walk


def activity(number, distance=2000, time=1500, pace=750.0, kind="walk", day=0):
    return {
        "id": number,
        "name": f"Activity {number}",
        "type": kind,
        "started_at": (START + timedelta(days=day)).isoformat(),
        "stats": {
            "distance_m": distance,
            "moving_time_s": time,
            "pace_s_per_km": pace,
        },
    }


def bests(app, activities, days=()):
    with app.app_context():
        return services.personal_bests(activities, list(days))


def test_no_activities_means_no_records(app):
    assert set(bests(app, []).values()) == {None}


def test_activity_without_movement_sets_no_record(app):
    still = activity(1, distance=0, time=0, pace=None)
    assert set(bests(app, [still]).values()) == {None}


def test_longest_distance_and_time_can_differ(app):
    records = bests(app, [activity(1, distance=5000, time=100), activity(2, time=9000)])
    assert records["longest_distance_m"]["activity_id"] == 1
    assert records["longest_moving_time_s"]["activity_id"] == 2


def test_fastest_pace_is_the_lowest_and_split_by_type(app):
    records = bests(
        app,
        [
            activity(1, pace=800),
            activity(2, pace=700),
            activity(3, pace=300, kind="run"),
        ],
    )
    assert records["fastest_walk_s_per_km"]["activity_id"] == 2
    assert records["fastest_run_s_per_km"]["value"] == 300


def test_short_activity_cannot_set_pace_record(app):
    records = bests(app, [activity(1, distance=999, pace=100)])
    assert records["fastest_walk_s_per_km"] is None
    assert records["longest_distance_m"]["value"] == 999
    records = bests(app, [activity(1, distance=1000, pace=100)])
    assert records["fastest_walk_s_per_km"]["value"] == 100


def test_tie_keeps_the_earlier_record(app):
    newer, older = activity(1, day=5), activity(2, day=1)
    records = bests(app, [newer, older])
    assert records["longest_distance_m"]["activity_id"] == 2
    assert records["fastest_walk_s_per_km"]["activity_id"] == 2


def test_best_day(app):
    days = [
        {"date": "2026-06-03", "steps": 900},
        {"date": "2026-06-02", "steps": 900},
        {"date": "2026-06-01", "steps": 100},
    ]
    best = bests(app, [], days)["most_steps_in_a_day"]
    assert best == {"value": 900, "date": "2026-06-02"}


def test_record_rows_skip_empty_records(app):
    rows = record_rows(bests(app, [activity(1, distance=500)]))
    assert [r["title"] for r in rows] == ["Longest distance", "Longest moving time"]
    assert rows[0]["text"] == "0.50 km"


def import_walk(client):
    client.post(
        "/api/import",
        data=gpx_bytes(straight_walk()),
        content_type="application/gpx+xml",
    )


def test_records_api_updates_after_delete(client):
    import_walk(client)
    records = client.get("/api/records").get_json()["records"]
    assert records["longest_distance_m"]["date"] == "2026-06-01"
    client.delete("/api/activities/1")
    records = client.get("/api/records").get_json()["records"]
    assert records["longest_distance_m"] is None


def test_dashboard_shows_records(client):
    assert b"No records yet" in client.get("/").data
    import_walk(client)
    page = client.get("/").data
    assert b"Longest distance" in page
    assert b"Most steps in a day" in page
