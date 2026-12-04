"""Core data types and input validation."""

from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite
from uuid import UUID

ACTIVITY_TYPES = ("walk", "run", "cycle")
DEFAULT_STEP_GOAL = 8000
STEP_GOAL_RANGE = (100, 100_000)
MAX_SENSOR_STEPS = 1_000_000


class ValidationError(ValueError):
    """Raised when user-supplied data is invalid."""


@dataclass(frozen=True)
class Point:
    """A single GPS fix."""

    lat: float
    lon: float
    time: datetime
    elevation: float | None = None
    accuracy: float | None = None


def parse_number(value, name, low, high):
    """Return value as a float if it is a finite number within [low, high]."""
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise ValidationError(f"{name} must be a number")
    try:
        number = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValidationError(f"{name} must be a number") from exc
    if not isfinite(number) or not low <= number <= high:
        raise ValidationError(f"{name} must be between {low} and {high}")
    return number


def parse_step_goal(value):
    """Return a daily step goal as a whole number within STEP_GOAL_RANGE."""
    number = parse_number(value, "daily_steps", *STEP_GOAL_RANGE)
    if not number.is_integer():
        raise ValidationError("daily_steps must be a whole number")
    return int(number)


def parse_client_id(value):
    """Return a client-made UUID as lowercase text, or None if there was none."""
    if value is None:
        return None
    try:
        if not isinstance(value, str):
            raise ValueError
        return str(UUID(value))
    except ValueError as exc:
        raise ValidationError("client_id must be a UUID") from exc


def parse_sensor_steps(value):
    """Return a step count from the phone's sensor as a whole number."""
    number = parse_number(value, "steps", 0, MAX_SENSOR_STEPS)
    if not number.is_integer():
        raise ValidationError("steps must be a whole number")
    return int(number)


def parse_time(value):
    """Parse an ISO 8601 timestamp that includes a timezone, and convert to UTC."""
    if not isinstance(value, str):
        raise ValidationError("time must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.strip())
        if parsed.tzinfo is None:
            raise ValidationError("time must include a timezone, for example Z")
        return parsed.astimezone(UTC)
    except ValidationError:
        raise
    except (ValueError, OverflowError) as exc:
        raise ValidationError(f"invalid time: {value!r}") from exc


def parse_point(data):
    """Build a Point from a dictionary such as one item of a JSON request."""
    if not isinstance(data, dict):
        raise ValidationError("each point must be an object")
    elevation = data.get("elevation")
    accuracy = data.get("accuracy")
    return Point(
        lat=parse_number(data.get("lat"), "lat", -90, 90),
        lon=parse_number(data.get("lon"), "lon", -180, 180),
        time=parse_time(data.get("time")),
        elevation=None
        if elevation is None
        else parse_number(elevation, "elevation", -500, 9000),
        accuracy=None
        if accuracy is None
        else parse_number(accuracy, "accuracy", 0, 100_000),
    )
