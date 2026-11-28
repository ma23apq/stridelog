import io
import re

import pytest

from .helpers import at, gpx_bytes, straight_walk


@pytest.fixture
def token(client):
    page = client.get("/").get_data(as_text=True)
    return re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)


def test_empty_dashboard(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Nothing recorded yet" in response.data


def test_demo_walk_shows_stats_and_route(client, token):
    response = client.post("/demo", data={"csrf_token": token}, follow_redirects=True)
    assert response.status_code == 200
    assert b"<polyline" in response.data
    assert b"Steps (est.)" in response.data
    assert b"Simulated walk" in client.get("/").data


@pytest.mark.parametrize("path", ["/demo", "/upload", "/profile"])
def test_post_without_token_is_rejected(client, path):
    assert client.post(path).status_code == 400


def test_wrong_token_is_rejected(client, token):
    assert client.post("/demo", data={"csrf_token": "é"}).status_code == 400


def upload(client, token, content):
    return client.post(
        "/upload",
        data={
            "csrf_token": token,
            "type": "walk",
            "name": "<script>x</script>",
            "file": (io.BytesIO(content), "walk.gpx"),
        },
        follow_redirects=True,
    )


def test_upload_escapes_names(client, token):
    response = upload(client, token, gpx_bytes(straight_walk()))
    assert b"&lt;script&gt;" in response.data
    assert b"<script>x" not in response.data


def test_upload_bad_file_shows_message(client, token):
    assert b"Import failed" in upload(client, token, b"bad").data


def test_activity_without_movement(client, token):
    response = upload(client, token, gpx_bytes([at(0)]))
    assert b"Not enough movement" in response.data


def test_save_profile(client, token):
    data = {"csrf_token": token, "height_cm": "182", "weight_kg": "75"}
    response = client.post("/profile", data=data, follow_redirects=True)
    assert b"Profile saved" in response.data
    assert b'value="182.0"' in response.data


def test_delete_activity(client, token):
    client.post("/demo", data={"csrf_token": token})
    response = client.post(
        "/activities/1/delete", data={"csrf_token": token}, follow_redirects=True
    )
    assert b"Activity deleted" in response.data


def test_missing_activity_page(client):
    assert client.get("/activities/5").status_code == 404
