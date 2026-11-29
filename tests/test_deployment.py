import pytest

from stridelog import auth, create_app, host_settings

HOST = "example.pythonanywhere.com"
KEY = "k" * 32


def test_local_defaults():
    settings = host_settings({})
    assert settings["PUBLIC"] is False
    assert settings["SESSION_COOKIE_SECURE"] is False
    assert HOST not in settings["TRUSTED_HOSTS"]
    assert settings["SECRET_KEY"] != host_settings({})["SECRET_KEY"]


def test_blank_host_list_stays_local():
    assert host_settings({"STRIDELOG_PUBLIC_HOSTS": " , "})["PUBLIC"] is False


def test_public_settings():
    environ = {
        "STRIDELOG_PUBLIC_HOSTS": f" {HOST}, other.example ",
        "STRIDELOG_SECRET_KEY": KEY,
    }
    settings = host_settings(environ)
    assert settings["TRUSTED_HOSTS"][-2:] == [HOST, "other.example"]
    assert settings["SESSION_COOKIE_SECURE"] is True
    assert settings["SECRET_KEY"] == KEY


@pytest.mark.parametrize("key", ["", "short", "k" * 31])
def test_public_server_needs_a_long_secret_key(key):
    with pytest.raises(RuntimeError, match="STRIDELOG_SECRET_KEY"):
        host_settings({"STRIDELOG_PUBLIC_HOSTS": HOST, "STRIDELOG_SECRET_KEY": key})


@pytest.fixture
def public_app(tmp_path, monkeypatch):
    monkeypatch.setenv("STRIDELOG_PUBLIC_HOSTS", HOST)
    monkeypatch.setenv("STRIDELOG_SECRET_KEY", KEY)
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "public.sqlite")})


def get(app, path, **kwargs):
    return app.test_client().get(path, base_url=f"https://{HOST}", **kwargs)


@pytest.mark.parametrize("path", ["/", "/login", "/activities/1/gpx"])
def test_public_dashboard_is_closed_without_a_password(public_app, path):
    response = get(public_app, path)
    assert response.status_code == 503
    assert b"Set a password first" in response.data


def test_public_dashboard_asks_for_the_password(public_app):
    with public_app.app_context():
        auth.set_password("a long enough password")
    assert get(public_app, "/").headers["Location"] == "/login"
    cookie = get(public_app, "/login").headers["Set-Cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_public_api_works_with_a_token(public_app):
    with public_app.app_context():
        _, token = auth.create_token("phone")
    headers = {"Authorization": f"Bearer {token}"}
    assert get(public_app, "/api/goal", headers=headers).status_code == 200


def test_other_hosts_are_still_rejected(public_app):
    client = public_app.test_client()
    assert client.get("/", base_url="https://evil.example").status_code == 400
