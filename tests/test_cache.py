import pytest

from stridelog import cache, db, services, stats
from stridelog.stats import Profile, compute_stats

from .helpers import straight_walk


@pytest.fixture
def calls(monkeypatch):
    """Count how often statistics are really calculated."""
    seen = []

    def counting(*args):
        seen.append(args)
        return compute_stats(*args)

    monkeypatch.setattr(stats, "compute_stats", counting)
    return seen


@pytest.fixture
def context(app):
    with app.app_context():
        yield


def add_walk(count=11):
    return db.create_activity("Walk", "walk", straight_walk(count=count))


def view():
    return services.all_activities()[0]


def test_second_read_uses_the_cache(context, calls):
    add_walk()
    first = view()
    assert view() == first
    assert len(calls) == 1


def test_cached_result_matches_a_fresh_calculation(context):
    add_walk()
    view()
    fresh = compute_stats(straight_walk(), Profile(), "walk").to_dict()
    assert view()["stats"] == fresh


def test_new_points_recalculate(context, calls):
    activity_id = add_walk(count=5)
    before = view()["stats"]["distance_m"]
    db.add_points(activity_id, straight_walk(count=11))
    assert view()["stats"]["distance_m"] > before
    assert len(calls) == 2


def test_profile_change_recalculates(context, calls):
    add_walk()
    before = view()["stats"]["steps"]
    db.save_profile(Profile(height_cm=200, weight_kg=70))
    assert view()["stats"]["steps"] < before
    assert len(calls) == 2


def test_code_change_recalculates(context, calls, monkeypatch):
    add_walk()
    view()
    monkeypatch.setattr(cache, "CODE_VERSION", "changed")
    view()
    assert len(calls) == 2


def test_empty_activity_is_cached(context, calls):
    db.create_activity("Empty", "walk")
    assert view()["started_at"] is None
    view()
    assert len(calls) == 1


def test_points_arriving_during_calculation_are_not_hidden(context, monkeypatch):
    activity_id = add_walk(count=5)
    stale = cache.ResultCache()  # counted 5 points
    db.add_points(activity_id, straight_walk(count=11))
    stale.get(db.get_activity(activity_id), Profile())  # reads all 11
    stale.save()
    assert view()["stats"]["points_used"] == 11


def test_delete_removes_cached_result(context):
    activity_id = add_walk()
    view()
    db.delete_activity(activity_id)
    assert db.get_cached_results() == {}


def test_saving_for_a_deleted_activity_does_nothing(context):
    db.save_cached_results([(99, "key", {})])
    assert db.get_cached_results() == {}
