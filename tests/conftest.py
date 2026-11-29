import pytest

from stridelog import auth, create_app


@pytest.fixture
def app(tmp_path):
    return create_app(
        {"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite"), "SECRET_KEY": "t"}
    )


@pytest.fixture
def client(app):
    """A test client that sends a valid API token with every request."""
    with app.app_context():
        _, token = auth.create_token("tests")
    test_client = app.test_client()
    test_client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return test_client


@pytest.fixture
def anonymous(app):
    """A test client without a token, like a browser or a stranger."""
    return app.test_client()
