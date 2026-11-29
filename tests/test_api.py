from .helpers import as_json, gpx_bytes, straight_walk

GPX = "application/gpx+xml"


def new_activity(client, **data):
    return client.post("/api/activities", json={"name": "Morning walk"} | data)


def send(client, activity_id, points):
    return client.post(
        f"/api/activities/{activity_id}/points", json={"points": as_json(points)}
    )


def test_record_a_walk_in_batches(client):
    activity_id = new_activity(client).get_json()["id"]
    points = straight_walk()
    assert send(client, activity_id, points[:6]).status_code == 201
    response = send(client, activity_id, points[6:])
    assert response.get_json()["activity"]["stats"]["distance_m"] > 69


def test_retrying_a_batch_adds_nothing(client):
    activity_id = new_activity(client).get_json()["id"]
    send(client, activity_id, straight_walk())
    assert send(client, activity_id, straight_walk()).get_json()["added"] == 0


def test_bad_batch_saves_nothing(client):
    activity_id = new_activity(client).get_json()["id"]
    points = as_json(straight_walk()) + [{"lat": 500}]
    response = client.post(
        f"/api/activities/{activity_id}/points", json={"points": points}
    )
    assert response.status_code == 400
    saved = client.get(f"/api/activities/{activity_id}").get_json()
    assert saved["stats"]["points_used"] == 0


def test_empty_and_oversized_batches(client):
    activity_id = new_activity(client).get_json()["id"]
    url = f"/api/activities/{activity_id}/points"
    assert client.post(url, json={"points": []}).status_code == 400
    assert client.post(url, json={"points": [{}] * 5001}).status_code == 400


def test_name_and_type_are_validated(client):
    assert new_activity(client, name=" ").status_code == 400
    assert new_activity(client, type="swim").status_code == 400


def test_non_json_request_is_rejected(client):
    response = client.post("/api/activities", data={"name": "x"})
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_malformed_json_is_rejected(client):
    response = client.post("/api/activities", data="{", content_type="application/json")
    assert response.status_code == 400


def test_too_large_request(app, client):
    app.config["MAX_CONTENT_LENGTH"] = 100
    response = new_activity(client, name="x" * 500)
    assert response.status_code == 413


def test_unknown_activity(client):
    assert client.get("/api/activities/99").status_code == 404
    assert client.delete("/api/activities/99").status_code == 404
    assert send(client, 99, straight_walk()).status_code == 404


def test_delete(client):
    activity_id = new_activity(client).get_json()["id"]
    send(client, activity_id, straight_walk())
    assert client.delete(f"/api/activities/{activity_id}").status_code == 204
    assert client.get("/api/activities").get_json()["activities"] == []
    # A new activity must not inherit the deleted points.
    assert new_activity(client).get_json()["stats"]["points_used"] == 0


def test_import_gpx(client):
    response = client.post(
        "/api/import?name=Park", data=gpx_bytes(straight_walk()), content_type=GPX
    )
    assert response.status_code == 201
    assert response.get_json()["name"] == "Park"


def test_failed_import_leaves_no_activity(client):
    assert client.post("/api/import", data=b"bad", content_type=GPX).status_code == 400
    assert client.get("/api/activities").get_json()["activities"] == []


def test_import_requires_gpx_content_type(client):
    response = client.post(
        "/api/import", data=gpx_bytes(straight_walk()), content_type="text/plain"
    )
    assert response.status_code == 400


def test_daily_summary_uses_local_date(client):
    # 23:30 UTC on 1 June is 00:30 on 2 June in London (summer time).
    activity_id = new_activity(client).get_json()["id"]
    points = [
        {"lat": 51.3, "lon": -0.5, "time": "2026-06-01T23:30:00Z"},
        {"lat": 51.3001, "lon": -0.5, "time": "2026-06-01T23:30:10Z"},
    ]
    client.post(f"/api/activities/{activity_id}/points", json={"points": points})
    day = client.get("/api/summary").get_json()["days"][0]
    assert day["date"] == "2026-06-02"
    assert day["activities"] == 1
    assert day["steps"] > 0


def test_summary_adds_activities_on_same_day(client):
    for step_m in (7.0, 6.5):
        data = gpx_bytes(straight_walk(step_m=step_m))
        client.post("/api/import", data=data, content_type=GPX)
    days = client.get("/api/summary").get_json()["days"]
    assert len(days) == 1
    assert days[0]["activities"] == 2


def test_profile(client):
    assert client.get("/api/profile").get_json()["height_cm"] == 170
    new = {"height_cm": 180, "weight_kg": 80}
    assert client.put("/api/profile", json=new).status_code == 200
    assert client.get("/api/profile").get_json() == new
    assert client.put("/api/profile", json={"height_cm": 1}).status_code == 400


def test_unknown_host_is_rejected(client):
    response = client.get("/api/profile", headers={"Host": "evil.example"})
    assert response.status_code == 400


def test_name_with_invalid_unicode_is_rejected(client):
    response = client.post(
        "/api/activities",
        data='{"name": "walk \\ud800"}',
        content_type="application/json",
    )
    assert response.status_code == 400
