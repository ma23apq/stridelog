from datetime import UTC

import pytest

from stridelog.models import ValidationError, parse_point

GOOD = {"lat": 51.3, "lon": -0.5, "time": "2026-06-01T10:00:00+01:00"}


def test_time_is_converted_to_utc():
    point = parse_point(GOOD)
    assert point.time.tzinfo == UTC
    assert point.time.hour == 9


@pytest.mark.parametrize(
    "change",
    [
        {"lat": 91},
        {"lon": -181},
        {"lat": "north"},
        {"lat": None},
        {"lat": True},
        {"lat": float("nan")},
        {"lat": 10**400},
        {"time": "2026-06-01T10:00:00"},
        {"time": "yesterday"},
        {"time": 5},
        {"accuracy": -1},
        {"elevation": float("inf")},
    ],
)
def test_invalid_values_are_rejected(change):
    with pytest.raises(ValidationError):
        parse_point(GOOD | change)


def test_point_must_be_an_object():
    with pytest.raises(ValidationError):
        parse_point([1, 2])
