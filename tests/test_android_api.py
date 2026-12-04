import pytest

from stridelog import db

from .helpers import straight_walk

CLIENT_ID = "3f2b8c1e-6a0d-4b7e-9c55-0d1f2a3b4c5d"


def create(client, **data):
    return client.post("/api/activities", json={"name": "Walk"} | data)


def count(client):
    return len(client.get("/api/activities").get_json()["activities"])


def test_repeating_a_client_id_returns_the_same_activity(client):
    first = create(client, client_id=CLIENT_ID)
    again = create(client, client_id=CLIENT_ID)
    assert first.status_code == 201
    assert again.status_code == 200
    assert again.get_json()["id"] == first.get_json()["id"]
    assert count(client) == 1


def test_a_retry_keeps_the_original_name_and_type(client):
    create(client, client_id=CLIENT_ID, name="First", type="run")
    again = create(client, client_id=CLIENT_ID, name="Second", type="walk").get_json()
    assert (again["name"], again["type"]) == ("First", "run")


def test_upper_case_client_id_is_the_same_id(client):
    first = create(client, client_id=CLIENT_ID).get_json()
    again = create(client, client_id=CLIENT_ID.upper()).get_json()
    assert again["id"] == first["id"]


def test_different_client_ids_make_different_activities(client):
    other = "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d"
    first = create(client, client_id=CLIENT_ID).get_json()
    second = create(client, client_id=other).get_json()
    assert first["id"] != second["id"]


def test_without_a_client_id_every_call_makes_an_activity(client):
    create(client)
    create(client)
    assert count(client) == 2


@pytest.mark.parametrize("bad", ["abc", "", 5, True, ["x"], "3f2b8c1e"])
def test_invalid_client_id_is_rejected(client, bad):
    response = create(client, client_id=bad)
    assert response.status_code == 400
    assert "UUID" in response.get_json()["error"]
    assert count(client) == 0


def test_a_deleted_activity_does_not_block_its_client_id(client):
    first = create(client, client_id=CLIENT_ID).get_json()
    client.delete(f"/api/activities/{first['id']}")
    second = create(client, client_id=CLIENT_ID)
    assert second.status_code == 201
    assert count(client) == 1


def test_a_lost_race_returns_the_winner(app, client, monkeypatch):
    winner = create(client, client_id=CLIENT_ID).get_json()
    original = db.find_client_activity
    calls = []

    def lookup(client_id):
        # The first lookup finds nothing, as if the other request had not saved yet.
        calls.append(client_id)
        return None if len(calls) == 1 else original(client_id)

    monkeypatch.setattr(db, "find_client_activity", lookup)
    again = create(client, client_id=CLIENT_ID)
    assert len(calls) == 2  # the save failed, then the winner was looked up
    assert again.status_code == 200
    assert again.get_json()["id"] == winner["id"]
    assert count(client) == 1


def put_steps(client, activity_id, steps):
    return client.put(
        f"/api/activities/{activity_id}/sensor-steps", json={"steps": steps}
    )


def test_sensor_steps_are_saved_and_listed(client):
    activity_id = create(client).get_json()["id"]
    response = put_steps(client, activity_id, 1234)
    assert response.status_code == 200
    assert response.get_json()["sensor_steps"] == 1234
    assert (
        client.get(f"/api/activities/{activity_id}").get_json()["sensor_steps"] == 1234
    )
    listed = client.get("/api/activities").get_json()["activities"]
    assert listed[0]["sensor_steps"] == 1234


def test_sensor_steps_start_empty_and_can_be_replaced(client):
    activity_id = create(client).get_json()["id"]
    assert (
        client.get(f"/api/activities/{activity_id}").get_json()["sensor_steps"] is None
    )
    put_steps(client, activity_id, 10)
    assert put_steps(client, activity_id, 20).get_json()["sensor_steps"] == 20
    assert put_steps(client, activity_id, 0).get_json()["sensor_steps"] == 0


@pytest.mark.parametrize("bad", [-1, 1.5, "many", None, True, 1_000_001, [3]])
def test_invalid_sensor_steps_are_rejected(client, bad):
    activity_id = create(client).get_json()["id"]
    assert put_steps(client, activity_id, bad).status_code == 400
    assert (
        client.get(f"/api/activities/{activity_id}").get_json()["sensor_steps"] is None
    )


def test_sensor_steps_for_unknown_activity(client):
    assert put_steps(client, 99, 5).status_code == 404


def test_rides_have_no_sensor_steps(client):
    ride = create(client, type="cycle").get_json()["id"]
    response = put_steps(client, ride, 100)
    assert response.status_code == 400
    assert "rides" in response.get_json()["error"]


def test_sensor_steps_need_a_token(anonymous):
    response = anonymous.put("/api/activities/1/sensor-steps", json={"steps": 5})
    assert response.status_code == 401


def test_deleting_an_activity_removes_its_sensor_steps(app, client):
    activity_id = create(client).get_json()["id"]
    put_steps(client, activity_id, 50)
    client.delete(f"/api/activities/{activity_id}")
    with app.app_context():
        assert db.get_sensor_steps() == {}


def test_sensor_steps_do_not_change_the_estimate_or_daily_totals(client):
    activity_id = create(client).get_json()["id"]
    points = [
        {"lat": p.lat, "lon": p.lon, "time": p.time.isoformat()}
        for p in straight_walk()
    ]
    client.post(f"/api/activities/{activity_id}/points", json={"points": points})
    before = client.get("/api/summary").get_json()
    put_steps(client, activity_id, 9999)
    after = client.get("/api/summary").get_json()
    assert before == after


def test_activity_page_shows_both_step_counts(client):
    activity_id = create(client).get_json()["id"]
    points = [
        {"lat": p.lat, "lon": p.lon, "time": p.time.isoformat()}
        for p in straight_walk()
    ]
    client.post(f"/api/activities/{activity_id}/points", json={"points": points})
    page = client.get(f"/activities/{activity_id}").get_data(as_text=True)
    assert "Steps (est.)" in page
    assert "Steps (phone sensor)" not in page
    put_steps(client, activity_id, 1234)
    page = client.get(f"/activities/{activity_id}").get_data(as_text=True)
    assert "Steps (phone sensor)" in page
    assert "1,234" in page
