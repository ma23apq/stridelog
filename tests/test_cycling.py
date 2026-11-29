import random
from dataclasses import replace
from math import cos, radians

import pytest

from stridelog import services
from stridelog.simulate import simulate_walk
from stridelog.stats import compute_stats, estimate_calories, estimate_steps

from .helpers import LAT, METRES_PER_DEGREE, START, at, gpx_bytes, straight_walk

MPH = 0.44704
EAST_METRES_PER_DEGREE = METRES_PER_DEGREE * cos(radians(LAT))


def ride(speed_mps=6.0, minutes=30, **kwargs):
    return simulate_walk(
        minutes=minutes, speed_mps=speed_mps, start_time=START, **kwargs
    )


def test_cycling_has_no_steps():
    assert estimate_steps(10_000, 170, "cycle") == 0
    assert compute_stats(ride(seed=1), activity_type="cycle").steps == 0


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("interval_s", [1, 5])
@pytest.mark.parametrize("speed", [3.0, 6.0, 12.0])
def test_noisy_ride_distance(speed, interval_s, seed):
    points = ride(speed, interval_s=interval_s, noise_m=3.0, seed=seed)
    stats = compute_stats(points, activity_type="cycle")
    assert stats.distance_m == pytest.approx(speed * 1800, rel=0.05)


@pytest.mark.parametrize("interval_s", [1, 5])
def test_street_corners_are_mostly_kept(interval_s):
    # 6 m/s around eight 100 m blocks, turning left and right alternately.
    points = []
    for second in range(0, 134, interval_s):
        blocks, rest = divmod(second * 6, 100)
        north = (blocks + 1) // 2 * 100 + (rest if blocks % 2 == 0 else 0)
        east = blocks // 2 * 100 + (rest if blocks % 2 else 0)
        point = at(second, north)
        points.append(replace(point, lon=point.lon + east / EAST_METRES_PER_DEGREE))
    ridden = (points[-1].time - points[0].time).total_seconds() * 6
    distance = compute_stats(points, activity_type="cycle").distance_m
    assert distance == pytest.approx(ridden, rel=0.08)


@pytest.mark.parametrize("seed", range(5))
def test_short_stop_adds_little_distance(seed):
    rng = random.Random(seed)
    points = [at(t, rng.gauss(0, 2.0)) for t in range(120)]
    assert compute_stats(points, activity_type="cycle").distance_m < 20


def test_fast_riding_is_not_treated_as_a_gps_jump():
    descent = straight_walk(step_m=100)  # 20 m/s
    assert compute_stats(descent, activity_type="cycle").distance_m > 950
    assert compute_stats(descent, activity_type="run").distance_m < 200


def test_impossible_jump_is_still_ignored():
    points = straight_walk(step_m=200)  # 40 m/s
    stats = compute_stats(points, activity_type="cycle")
    assert stats.points_ignored > 0


@pytest.mark.parametrize(
    ("mph", "met"),
    [
        (5, 4.0),
        (9.9, 4.0),
        (10.1, 6.8),
        (12.1, 8.0),
        (14.1, 10.0),
        (16.1, 12.0),
        (19.9, 12.0),
        (20.1, 16.8),
        (35, 16.8),
    ],
)
def test_cycling_calories_follow_speed(mph, met):
    # One hour at 70 kg uses MET x 70 kcal.
    kcal = estimate_calories(3600, mph * MPH, 70, "cycle")
    assert kcal == pytest.approx(met * 70)


def activity(number, kind, distance, pace):
    return {
        "id": number,
        "name": kind,
        "type": kind,
        "started_at": START.isoformat(),
        "stats": {
            "distance_m": distance,
            "moving_time_s": distance * pace / 1000,
            "pace_s_per_km": pace,
        },
    }


def test_rides_have_their_own_records(app):
    activities = [activity(1, "walk", 3000, 700), activity(2, "cycle", 20_000, 180)]
    with app.app_context():
        records = services.personal_bests(activities, [])
    assert records["longest_distance_m"]["activity_id"] == 1
    assert records["longest_moving_time_s"]["activity_id"] == 1
    assert records["longest_ride_m"]["activity_id"] == 2
    assert records["fastest_ride_s_per_km"]["value"] == 180


def test_short_ride_cannot_set_speed_record(app):
    with app.app_context():
        records = services.personal_bests([activity(1, "cycle", 4999, 100)], [])
    assert records["fastest_ride_s_per_km"] is None
    assert records["longest_ride_m"]["value"] == 4999


def import_ride(client):
    return client.post(
        "/api/import?type=cycle",
        data=gpx_bytes(straight_walk(count=200, step_m=30)),
        content_type="application/gpx+xml",
    )


def test_api_ride_counts_distance_but_not_steps(client):
    assert import_ride(client).status_code == 201
    day = client.get("/api/summary").get_json()["days"][0]
    assert day["distance_m"] > 5000
    assert day["calories_kcal"] > 0
    assert day["steps"] == 0


def test_ride_pages_show_speed_instead_of_steps(client):
    import_ride(client)
    page = client.get("/activities/1").data
    assert b"Average speed" in page and b"km/h" in page
    assert b"Steps (est.)" not in page and b"Pace per km" not in page
    dashboard = client.get("/").data
    assert b"Longest ride" in dashboard and b"Fastest ride" in dashboard
    assert b"<option>cycle</option>" in dashboard


def test_ride_export_keeps_its_type(client):
    import_ride(client)
    assert b"<type>cycle</type>" in client.get("/api/activities/1/gpx").data
