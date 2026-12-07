import random

import pytest

from stridelog.simulate import simulate_walk
from stridelog.stats import Profile, compute_stats, estimate_calories, estimate_steps

from .helpers import at, straight_walk


def test_no_points():
    assert compute_stats([]).distance_m == 0


def test_single_point_has_no_distance_or_pace():
    stats = compute_stats([at(0)])
    assert stats.distance_m == 0
    assert stats.pace_s_per_km is None


def test_straight_walk():
    stats = compute_stats(straight_walk())
    assert stats.distance_m == pytest.approx(70, abs=0.5)
    assert stats.moving_time_s == 50
    assert stats.avg_speed_mps == pytest.approx(1.4, abs=0.02)
    assert stats.points_used == 11


def test_order_of_points_does_not_matter():
    points = straight_walk()
    shuffled = random.Random(1).sample(points, len(points))
    assert compute_stats(shuffled) == compute_stats(points)


def test_standing_still_jitter_is_ignored():
    points = [at(i * 5, (i % 2) * 2.0) for i in range(100)]
    stats = compute_stats(points)
    assert stats.distance_m == 0
    assert stats.moving_time_s == 0


def test_wandering_within_the_reported_accuracy_is_ignored():
    # 10 m swings every 20 s are more than the 6 m jitter limit, but a fix that
    # admits 15 m of error does not prove the phone moved.
    vague = [at(i * 20, (i % 2) * 10.0, accuracy=15.0) for i in range(30)]
    assert compute_stats(vague).distance_m == 0
    # The same swings from a fix that claims 3 m are believed.
    sharp = [at(i * 20, (i % 2) * 10.0, accuracy=3.0) for i in range(30)]
    assert compute_stats(sharp).distance_m == pytest.approx(290, abs=1)


def test_walking_with_poor_accuracy_still_counts():
    points = [at(i, i * 1.4, accuracy=15.0) for i in range(300)]
    assert compute_stats(points).distance_m == pytest.approx(1.4 * 299, rel=0.06)


def test_inaccurate_fix_is_ignored():
    points = straight_walk() + [at(27, 500, accuracy=200)]
    stats = compute_stats(points)
    assert stats.distance_m == pytest.approx(70, abs=0.5)
    assert stats.points_ignored == 1


def test_gps_jump_is_ignored():
    points = straight_walk() + [at(27, 500)]
    stats = compute_stats(points)
    assert stats.distance_m == pytest.approx(70, abs=0.5)
    assert stats.points_ignored == 1


def test_bad_first_fix_does_not_add_distance():
    points = [at(-5, 1000)] + straight_walk()
    stats = compute_stats(points)
    assert stats.distance_m < 70


def test_duplicate_timestamp_is_ignored():
    stats = compute_stats(straight_walk() + [at(25, 36)])
    assert stats.points_ignored == 1


def test_gap_is_not_counted_as_walking():
    before = straight_walk()
    after = [at(1000 + i * 5, 300 + i * 7) for i in range(11)]
    stats = compute_stats(before + after)
    assert stats.distance_m == pytest.approx(140, abs=1)
    assert stats.moving_time_s == 100
    assert stats.elapsed_time_s == 1050


def test_long_pause_does_not_inflate_moving_time():
    pause = [at(50 + i * 5, 70) for i in range(1, 121)]
    resume = [at(655 + i * 5, 77 + i * 7) for i in range(10)]
    stats = compute_stats(straight_walk() + pause + resume)
    assert stats.moving_time_s < 120


def test_speed_limit_depends_on_activity_type():
    fast = straight_walk(step_m=40)  # 8 m/s
    assert compute_stats(fast, activity_type="run").distance_m > 390
    assert compute_stats(fast, activity_type="walk").distance_m < 100


def test_elevation_gain_ignores_noise():
    heights = [10, 11, 10, 11, 20, 19, 30, 10]
    points = [at(i * 5, i * 7, elevation=height) for i, height in enumerate(heights)]
    assert compute_stats(points).elevation_gain_m == 20


def test_steps_use_height():
    assert estimate_steps(1000, 170) == 1417
    assert estimate_steps(1000, 190) < estimate_steps(1000, 150)


def test_calories_acsm_walking():
    # 80 m/min: VO2 = 11.5; 11.5 * 70 / 1000 * 5 = 4.025 kcal/min
    assert estimate_calories(600, 80 / 60, 70) == pytest.approx(40.25)


def test_running_costs_more_than_walking():
    assert estimate_calories(600, 3, 70, "run") > estimate_calories(600, 3, 70)


def test_no_moving_time_means_no_calories():
    assert estimate_calories(0, 0, 70) == 0


def test_heavier_person_burns_more():
    points = straight_walk()
    light = compute_stats(points, Profile(weight_kg=50))
    heavy = compute_stats(points, Profile(weight_kg=100))
    assert heavy.calories_kcal > light.calories_kcal


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("interval_s", [1, 5])
@pytest.mark.parametrize("noise_m", [1.0, 3.0])
def test_noisy_walk_is_close_to_truth(noise_m, interval_s, seed):
    points = simulate_walk(noise_m=noise_m, interval_s=interval_s, seed=seed)
    stats = compute_stats(points)
    assert stats.distance_m == pytest.approx(1.4 * 20 * 60, rel=0.06)


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("interval_s", [1, 5])
def test_standing_still_with_noisy_gps(interval_s, seed):
    rng = random.Random(seed)
    points = [at(t, rng.gauss(0, 2.0)) for t in range(0, 600, interval_s)]
    assert compute_stats(points).distance_m < 30
