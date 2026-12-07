"""Turn raw GPS points into activity statistics.

GPS readings are noisy: a phone lying still appears to wander by several metres,
and a single bad fix can jump hundreds of metres. The filter below removes that
noise before anything is added up. See docs/ARCHITECTURE.md for the reasoning.
"""

from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, replace
from statistics import fmean

from .geo import haversine_m

MAX_ACCURACY_M = 30.0  # ignore fixes less accurate than this
MIN_MOVE_M = 6.0  # smaller displacements are treated as jitter
# A move must also exceed this multiple of the fix's reported accuracy to count, so a
# phone reporting 15 m error cannot add distance by wandering 10 m while standing still.
ACCURACY_MOVE_FACTOR = 1.25
# Average each fix with neighbours this many seconds either side. Bikes use less,
# because a wide window cuts off corners at speed.
SMOOTHING_S = {"walk": 5.0, "run": 5.0, "cycle": 3.0}
JUMP_TOLERANCE_M = 12.0  # ordinary GPS scatter allowed on top of the speed limit
MAX_SPEED_MPS = {"walk": 5.0, "run": 12.0, "cycle": 25.0}  # faster is a GPS jump
MIN_MOVING_SPEED_MPS = 0.5  # caps the time counted for a slow segment
MAX_GAP_S = 120.0  # a longer silence means tracking was interrupted
RESYNC_AFTER = 3  # consecutive rejected fixes before trusting the new position
ELEVATION_THRESHOLD_M = 3.0  # smaller climbs are treated as noise

# Stride length as a fraction of height (a common rule of thumb, not a measurement).
STRIDE_FACTOR = {"walk": 0.415, "run": 0.65}

MPS_PER_MPH = 0.44704
# (lowest speed in mph, MET) for road cycling, from the 2024 Adult Compendium of
# Physical Activities, codes 01010 to 01060: https://pacompendium.com/bicycling/
CYCLING_MET = (
    (20, 16.8),
    (16, 12.0),
    (14, 10.0),
    (12, 8.0),
    (10, 6.8),
    (0, 4.0),
)


@dataclass(frozen=True)
class Profile:
    height_cm: float = 170.0
    weight_kg: float = 70.0


@dataclass(frozen=True)
class ActivityStats:
    distance_m: float = 0.0
    moving_time_s: float = 0.0
    elapsed_time_s: float = 0.0
    avg_speed_mps: float = 0.0
    pace_s_per_km: float | None = None
    steps: int = 0
    calories_kcal: float = 0.0
    elevation_gain_m: float = 0.0
    points_used: int = 0
    points_ignored: int = 0

    def to_dict(self):
        return asdict(self)


def split_track(points, max_speed):
    """Drop unbelievable fixes and split the rest wherever tracking broke off.

    Returns (segments, number_of_points_ignored).
    """
    usable = sorted(
        (p for p in points if p.accuracy is None or p.accuracy <= MAX_ACCURACY_M),
        key=lambda p: p.time,
    )
    ignored = len(points) - len(usable)
    segments = []
    previous = None  # last believable fix
    rejected = 0

    for point in usable:
        dt = (point.time - previous.time).total_seconds() if previous else None
        if dt is None or dt > MAX_GAP_S:
            segments.append([point])
        elif dt <= 0:
            ignored += 1
            continue
        elif (
            haversine_m(previous.lat, previous.lon, point.lat, point.lon)
            > max_speed * dt + JUMP_TOLERANCE_M
        ):
            rejected += 1
            if rejected < RESYNC_AFTER:
                ignored += 1
                continue
            # The old position was probably wrong: restart, ignoring the jump.
            segments.append([point])
        else:
            segments[-1].append(point)
        previous = point
        rejected = 0

    return segments, ignored


def smooth(segment, window_s):
    """Moving average of position over a time window.

    The window shrinks near both ends, so the first and last fixes stay put.
    """
    times = [p.time.timestamp() for p in segment]
    result = []
    for time, point in zip(times, segment, strict=True):
        half = min(window_s, time - times[0], times[-1] - time)
        window = segment[
            bisect_left(times, time - half) : bisect_right(times, time + half)
        ]
        result.append(
            replace(
                point,
                lat=fmean(p.lat for p in window),
                lon=fmean(p.lon for p in window),
            )
        )
    return result


def filter_track(points, activity_type="walk"):
    """Return (segments, distance_m, moving_time_s, points_ignored).

    Each segment is a list of counted points with no interruption between them.
    """
    raw_segments, ignored = split_track(points, MAX_SPEED_MPS[activity_type])
    segments = []
    distance = moving = 0.0
    for raw in raw_segments:
        smoothed = smooth(raw, SMOOTHING_S[activity_type])
        counted = [smoothed[0]]
        for point in smoothed[1:]:
            anchor = counted[-1]
            step = haversine_m(anchor.lat, anchor.lon, point.lat, point.lon)
            if step < max(MIN_MOVE_M, ACCURACY_MOVE_FACTOR * (anchor.accuracy or 0)):
                continue
            distance += step
            since_anchor = (point.time - anchor.time).total_seconds()
            moving += min(since_anchor, step / MIN_MOVING_SPEED_MPS)
            counted.append(point)
        segments.append(counted)
    return segments, distance, moving, ignored


def elevation_gain_m(segments):
    """Total climb, ignoring wobbles smaller than ELEVATION_THRESHOLD_M."""
    gain = 0.0
    for segment in segments:
        reference = None
        for point in segment:
            if point.elevation is None:
                continue
            if reference is None:
                reference = point.elevation
            change = point.elevation - reference
            if change >= ELEVATION_THRESHOLD_M:
                gain += change
                reference = point.elevation
            elif change <= -ELEVATION_THRESHOLD_M:
                reference = point.elevation
    return gain


def estimate_steps(distance_m, height_cm, activity_type="walk"):
    if activity_type not in STRIDE_FACTOR:  # cycling takes no steps
        return 0
    stride_m = height_cm / 100 * STRIDE_FACTOR[activity_type]
    return round(distance_m / stride_m)


def estimate_calories(moving_time_s, avg_speed_mps, weight_kg, activity_type="walk"):
    """Gross energy use, ignoring hills and wind.

    Walking and running use the ACSM equations. Cycling uses a MET value for the
    average speed, where 1 MET is about 1 kcal per kg per hour.
    """
    if moving_time_s <= 0:
        return 0.0
    if activity_type == "cycle":
        mph = avg_speed_mps / MPS_PER_MPH
        met = next(met for lowest, met in CYCLING_MET if mph >= lowest)
        return met * weight_kg * moving_time_s / 3600
    metres_per_minute = avg_speed_mps * 60
    cost = 0.1 if activity_type == "walk" else 0.2
    vo2 = cost * metres_per_minute + 3.5  # ml of oxygen per kg per minute
    kcal_per_minute = vo2 * weight_kg / 1000 * 5
    return kcal_per_minute * moving_time_s / 60


def compute_stats(points, profile=Profile(), activity_type="walk"):
    if not points:
        return ActivityStats()
    segments, distance, moving, ignored = filter_track(points, activity_type)
    speed = distance / moving if moving else 0.0
    times = [p.time for p in points]
    return ActivityStats(
        distance_m=round(distance, 1),
        moving_time_s=round(moving, 1),
        elapsed_time_s=(max(times) - min(times)).total_seconds(),
        avg_speed_mps=round(speed, 2),
        pace_s_per_km=round(1000 / speed, 1) if speed else None,
        steps=estimate_steps(distance, profile.height_cm, activity_type),
        calories_kcal=round(
            estimate_calories(moving, speed, profile.weight_kg, activity_type), 1
        ),
        elevation_gain_m=round(elevation_gain_m(segments), 1),
        points_used=sum(len(s) for s in segments),
        points_ignored=ignored,
    )
