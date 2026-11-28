import pytest

from stridelog.gpx import parse_gpx
from stridelog.models import ValidationError

from .helpers import gpx_bytes, straight_walk


def test_reads_track_points():
    points = parse_gpx(gpx_bytes(straight_walk()))
    assert len(points) == 11
    assert points[0].elevation == 40


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"not xml",
        b"<html></html>",
        b"<gpx></gpx>",
        b'<gpx><trkpt lat="1" lon="1"/></gpx>',
        b'<gpx><trkpt lat="999" lon="1">'
        b"<time>2026-01-01T00:00:00Z</time></trkpt></gpx>",
        b'<?xml version="1.0" encoding="nonsense"?><gpx></gpx>',
    ],
)
def test_bad_files_are_rejected(data):
    with pytest.raises(ValidationError):
        parse_gpx(data)


def test_entity_expansion_is_blocked():
    data = b'<!DOCTYPE gpx [<!ENTITY a "aaaa">]><gpx>&a;</gpx>'
    with pytest.raises(ValidationError, match="DOCTYPE"):
        parse_gpx(data)
