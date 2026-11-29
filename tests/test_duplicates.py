import io

from stridelog.gpx import build_gpx

from .helpers import at, straight_walk

GPX = "application/gpx+xml"


def import_points(client, points, name="Walk"):
    data = build_gpx(name, "walk", points)
    return client.post(f"/api/import?name={name}", data=data, content_type=GPX)


def count(client):
    return len(client.get("/api/activities").get_json()["activities"])


def test_same_file_is_imported_once(client):
    first = import_points(client, straight_walk()).get_json()
    again = import_points(client, straight_walk(), name="Renamed")
    assert again.status_code == 409
    assert again.get_json()["activity_id"] == first["id"]
    assert count(client) == 1


def test_export_of_a_simulated_walk_is_recognised(client):
    token = client.get("/").get_data(as_text=True)
    token = token.split('name="csrf_token" value="')[1].split('"')[0]
    client.post("/demo", data={"csrf_token": token})
    exported = client.get("/api/activities/1/gpx").data
    response = client.post("/api/import", data=exported, content_type=GPX)
    assert response.status_code == 409

    page = client.post(
        "/upload",
        data={
            "csrf_token": token,
            "type": "walk",
            "file": (io.BytesIO(exported), "walk.gpx"),
        },
        follow_redirects=True,
    )
    assert b"already saved" in page.data
    assert count(client) == 1


def test_repeated_timestamp_in_file_is_still_recognised(client):
    points = straight_walk() + [at(0, 500)]
    import_points(client, points)
    assert import_points(client, points).status_code == 409


def test_different_route_at_the_same_time_is_allowed(client):
    import_points(client, straight_walk())
    assert import_points(client, straight_walk(step_m=6.0)).status_code == 201


def test_longer_version_of_a_walk_is_allowed(client):
    import_points(client, straight_walk(count=5))
    assert import_points(client, straight_walk(count=11)).status_code == 201


def test_can_import_again_after_deleting(client):
    import_points(client, straight_walk())
    client.delete("/api/activities/1")
    assert import_points(client, straight_walk()).status_code == 201
