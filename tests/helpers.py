from datetime import UTC, datetime, timedelta

from stridelog.models import Point

START = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
LAT, LON = 51.3190, -0.5590
METRES_PER_DEGREE = 111_195.0


def at(seconds, north_m=0.0, **extra):
    """A point north_m metres north of the start, seconds after START."""
    return Point(
        LAT + north_m / METRES_PER_DEGREE,
        LON,
        START + timedelta(seconds=seconds),
        **extra,
    )


def straight_walk(count=11, step_m=7.0, interval_s=5):
    return [at(i * interval_s, i * step_m) for i in range(count)]


def as_json(points):
    return [{"lat": p.lat, "lon": p.lon, "time": p.time.isoformat()} for p in points]


def gpx_bytes(points):
    body = "".join(
        f'<trkpt lat="{p.lat}" lon="{p.lon}"><ele>40</ele>'
        f"<time>{p.time.isoformat()}</time></trkpt>"
        for p in points
    )
    return (
        '<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1">'
        f"<trk><trkseg>{body}</trkseg></trk></gpx>"
    ).encode()
