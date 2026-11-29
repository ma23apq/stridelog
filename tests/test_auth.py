import pytest

from stridelog import auth, db


def api_routes(app):
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/api/"):
            url = rule.rule.replace("<int:activity_id>", "1")
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                yield method, url


def make_token(app, name="phone"):
    with app.app_context():
        return auth.create_token(name)


def get_goal(client, header):
    return client.get("/api/goal", headers={"Authorization": header})


def test_every_api_route_needs_a_token(app, anonymous):
    routes = list(api_routes(app))
    assert len(routes) >= 15
    for method, url in routes:
        response = anonymous.open(url, method=method)
        assert response.status_code == 401, (method, url)
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_rejected_request_changes_nothing(app, client, anonymous):
    anonymous.post("/api/activities", json={"name": "Intruder"})
    assert client.get("/api/activities").get_json()["activities"] == []


def test_valid_token(app, anonymous):
    _, token = make_token(app)
    assert get_goal(anonymous, f"Bearer {token}").status_code == 200
    assert get_goal(anonymous, f"bearer {token}").status_code == 200


@pytest.mark.parametrize(
    "template", ["", "Bearer", "Bearer ", "{token}", "Basic {token}", "Bearer {token}x"]
)
def test_bad_header(app, anonymous, template):
    _, token = make_token(app)
    assert get_goal(anonymous, template.format(token=token)).status_code == 401


def test_token_in_query_string_is_not_accepted(app, anonymous):
    _, token = make_token(app)
    assert anonymous.get(f"/api/goal?token={token}").status_code == 401


def test_tokens_are_unique_and_only_hashes_are_stored(app):
    (_, first), (_, second) = make_token(app), make_token(app)
    assert first != second
    assert first.startswith("sl_") and len(first) > 40
    with app.app_context():
        rows = db.get_db().execute("SELECT * FROM api_token").fetchall()
    stored = " ".join(str(value) for row in rows for value in row)
    assert first not in stored
    assert auth.hash_token(first) in stored


def test_revoked_token_stops_working(app, anonymous):
    token_id, token = make_token(app)
    _, other = make_token(app, "laptop")
    result = app.test_cli_runner().invoke(args=["token", "revoke", str(token_id)])
    assert result.exit_code == 0
    assert get_goal(anonymous, f"Bearer {token}").status_code == 401
    assert get_goal(anonymous, f"Bearer {other}").status_code == 200


def test_cli_create_and_list(app, anonymous):
    runner = app.test_cli_runner()
    assert "No tokens." in runner.invoke(args=["token", "list"]).output
    token = runner.invoke(args=["token", "create", "phone"]).output.split()[-1]
    assert get_goal(anonymous, f"Bearer {token}").status_code == 200
    listing = runner.invoke(args=["token", "list"]).output
    assert "phone" in listing
    assert token not in listing


@pytest.mark.parametrize(
    "arguments", [["create", " "], ["create", "x" * 51], ["revoke", "99"]]
)
def test_cli_errors(app, arguments):
    assert app.test_cli_runner().invoke(args=["token", *arguments]).exit_code != 0


def test_dashboard_still_opens_without_a_token(anonymous):
    assert anonymous.get("/").status_code == 200
