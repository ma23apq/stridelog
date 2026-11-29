import pytest

from stridelog import auth

PASSWORD = "correct horse battery"


@pytest.fixture
def protected(app, anonymous):
    with app.app_context():
        auth.set_password(PASSWORD)
    return anonymous


def form_token(browser, path="/login"):
    page = browser.get(path).get_data(as_text=True)
    return page.split('name="csrf_token" value="')[1].split('"')[0]


def log_in(browser, password=PASSWORD):
    data = {"csrf_token": form_token(browser), "password": password}
    return browser.post("/login", data=data)


def web_routes(app):
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith("web.") and rule.endpoint != "web.login":
            url = rule.rule.replace("<int:activity_id>", "1")
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                yield method, url


def test_dashboard_is_open_without_a_password(anonymous):
    response = anonymous.get("/")
    assert response.status_code == 200
    assert b"Log out" not in response.data
    assert anonymous.get("/login").headers["Location"] == "/"


def test_every_page_needs_login(app, protected):
    routes = list(web_routes(app))
    assert len(routes) >= 8
    for method, url in routes:
        response = protected.open(url, method=method)
        assert response.status_code == 302, (method, url)
        assert response.headers["Location"] == "/login"


def test_login_and_logout(protected):
    assert log_in(protected).headers["Location"] == "/"
    page = protected.get("/")
    assert b"Log out" in page.data
    assert page.headers["Cache-Control"] == "no-store"
    token = form_token(protected, "/")
    protected.post("/logout", data={"csrf_token": token})
    assert protected.get("/").status_code == 302


def test_wrong_password(protected):
    response = log_in(protected, "wrong password")
    assert response.status_code == 401
    assert b"Wrong password" in response.data
    assert protected.get("/").status_code == 302


def test_login_needs_form_token(protected):
    response = protected.post("/login", data={"password": PASSWORD})
    assert response.status_code == 400


def test_logout_needs_form_token(protected):
    log_in(protected)
    assert protected.post("/logout").status_code == 400
    assert protected.get("/").status_code == 200


def test_changing_password_ends_sessions(app, protected):
    log_in(protected)
    with app.app_context():
        auth.set_password("a different password")
    assert protected.get("/").status_code == 302


def test_login_does_not_grant_api_access(protected):
    log_in(protected)
    assert protected.get("/api/goal").status_code == 401


def test_lockout_blocks_even_the_right_password(app, protected):
    now = [1000.0]
    app.extensions["login_throttle"] = auth.LoginThrottle(clock=lambda: now[0])
    for _ in range(auth.MAX_FAILED_LOGINS):
        assert log_in(protected, "wrong password").status_code == 401
    assert log_in(protected).status_code == 429
    now[0] += auth.LOCKOUT_S + 1
    assert log_in(protected).status_code == 302


def test_success_resets_the_failure_count(app, protected):
    throttle = app.extensions["login_throttle"]
    log_in(protected, "wrong password")
    log_in(protected)
    assert throttle.failures == []


def test_password_is_not_stored_as_text(app, protected):
    with app.app_context():
        assert PASSWORD not in auth.db.get_password_hash()


def test_cli_set_and_remove(app, anonymous):
    runner = app.test_cli_runner()
    typed = f"{PASSWORD}\n{PASSWORD}\n"
    result = runner.invoke(args=["password", "set"], input=typed)
    assert result.exit_code == 0
    assert PASSWORD not in result.output  # hidden while typing
    assert anonymous.get("/").status_code == 302
    assert runner.invoke(args=["password", "remove"]).exit_code == 0
    assert anonymous.get("/").status_code == 200


def test_cli_errors(app):
    runner = app.test_cli_runner()
    short = runner.invoke(args=["password", "set"], input="short\nshort\n")
    assert short.exit_code != 0
    assert "at least 10" in short.output
    assert runner.invoke(args=["password", "remove"]).exit_code != 0
