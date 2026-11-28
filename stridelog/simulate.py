"""Generate realistic fake walks so the app can be developed without a phone."""

import random
from datetime import UTC, datetime, timedelta
from math import cos, pi, radians, sin

from .models import Point

METRES_PER_DEGREE = 111_195.0


def simulate_walk(
    minutes=20,
    speed_mps=1.4,
    interval_s=5,
    start=(51.3190, -0.5590),
    start_time=None,
    noise_m=1.0,
    seed=None,
):
    """Return points for a roughly circular route that ends near where it began."""
    rng = random.Random(seed)
    start_time = start_time or datetime.now(UTC) - timedelta(minutes=minutes)
    count = int(minutes * 60 / interval_s)
    radius = speed_mps * minutes * 60 / (2 * pi)
    lat0, lon0 = start
    points = []
    for i in range(count + 1):
        angle = 2 * pi * i / count if count else 0.0
        north = radius * sin(angle) + rng.gauss(0, noise_m)
        east = radius * (1 - cos(angle)) + rng.gauss(0, noise_m)
        points.append(
            Point(
                lat=lat0 + north / METRES_PER_DEGREE,
                lon=lon0 + east / (METRES_PER_DEGREE * cos(radians(lat0))),
                time=start_time + timedelta(seconds=i * interval_s),
                elevation=round(40 + 8 * sin(angle), 1),
                accuracy=5.0,
            )
        )
    return points
