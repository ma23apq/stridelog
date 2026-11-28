import pytest

from stridelog.geo import haversine_m


def test_same_point_is_zero():
    assert haversine_m(51.3, -0.5, 51.3, -0.5) == 0


def test_one_degree_of_latitude():
    assert haversine_m(0, 0, 1, 0) == pytest.approx(111_195, abs=1)


def test_london_to_paris():
    distance = haversine_m(51.5074, -0.1278, 48.8566, 2.3522)
    assert distance == pytest.approx(343_500, rel=0.01)


def test_symmetric():
    assert haversine_m(1, 2, 3, 4) == pytest.approx(haversine_m(3, 4, 1, 2))


def test_antipodes_do_not_crash():
    assert haversine_m(0, 0, 0, 180) == pytest.approx(20_015_115, rel=0.001)
