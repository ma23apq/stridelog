from xml.etree import ElementTree

import pytest

from stridelog.gpx import build_gpx, parse_gpx
from stridelog.stats import compute_stats

from .helpers import at, straight_walk

GPX = "{http://www.topografix.com/GPX/1/1}"


def test_round_trip_keeps_every_field():
    original = [at(0, elevation=40.5, accuracy=4.25), at(5.5, 7)]
    restored = parse_gpx(build_gpx("Walk", "walk", original))
    for before, after in zip(original, restored, strict=True):
        assert after.time == before.time
        assert after.lat == pytest.approx(before.lat, abs=1e-7)
        assert after.lon == pytest.approx(before.lon, abs=1e-7)
        assert after.elevation == before.elevation
        assert after.accuracy == before.accuracy


def test_round_trip_keeps_statistics():
    points = straight_walk() + [at(27, 500, accuracy=200.0)]
    restored = parse_gpx(build_gpx("Walk", "walk", points))
    assert compute_stats(restored) == compute_stats(points)


def test_name_is_escaped_and_illegal_characters_removed():
    data = build_gpx("<Tom & Jo>\x00\x0b", "run", [at(0)])
    root = ElementTree.fromstring(data)
    assert root.find(f"{GPX}trk/{GPX}name").text == "<Tom & Jo>"
    assert root.find(f"{GPX}trk/{GPX}type").text == "run"


def test_small_coordinates_avoid_scientific_notation():
    point = at(0)
    point = type(point)(0.00001, -0.00001, point.time)
    assert b'lat="0.0000100" lon="-0.0000100"' in build_gpx("x", "walk", [point])


def import_walk(client):
    data = build_gpx("Park", "walk", straight_walk())
    client.post("/api/import", data=data, content_type="application/gpx+xml")


def test_download(client):
    import_walk(client)
    response = client.get("/api/activities/1/gpx")
    assert response.status_code == 200
    assert response.mimetype == "application/gpx+xml"
    assert response.headers["Content-Disposition"] == (
        'attachment; filename="stridelog-2026-06-01-1.gpx"'
    )
    assert len(parse_gpx(response.data)) == 11


def test_download_missing_or_empty_activity(client):
    assert client.get("/api/activities/1/gpx").status_code == 404
    client.post("/api/activities", json={"name": "Empty"})
    assert client.get("/api/activities/1/gpx").status_code == 404
    assert b"Download GPX" not in client.get("/activities/1").data


def test_activity_page_calls_climb_approximate(client):
    import_walk(client)
    page = client.get("/activities/1").get_data(as_text=True)
    assert "Climb (approx.)" in page


def test_activity_page_has_download_link(client):
    import_walk(client)
    assert b'href="/activities/1/gpx"' in client.get("/activities/1").data


def test_dashboard_download_needs_no_token(client, anonymous):
    assert anonymous.get("/activities/1/gpx").status_code == 404
    import_walk(client)
    response = anonymous.get("/activities/1/gpx")
    assert response.status_code == 200
    assert response.data == client.get("/api/activities/1/gpx").data
