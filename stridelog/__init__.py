"""StrideLog: a local-first GPS activity tracker built with Flask."""

import os
from pathlib import Path

from flask import Flask

from . import api, auth, db, web

__version__ = "0.2.0"

LOCAL_HOSTS = ["localhost", "127.0.0.1", "penguin.linux.test"]
MIN_SECRET_KEY_LENGTH = 32


def host_settings(environ):
    """Settings for local use, or for a public server if public hosts are named."""
    secret_key = environ.get("STRIDELOG_SECRET_KEY", "")
    names = environ.get("STRIDELOG_PUBLIC_HOSTS", "").split(",")
    public_hosts = [name.strip() for name in names if name.strip()]
    if public_hosts and len(secret_key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            "A public server needs STRIDELOG_SECRET_KEY with at least "
            f"{MIN_SECRET_KEY_LENGTH} characters"
        )
    return {
        "SECRET_KEY": secret_key or os.urandom(32),
        # Rejecting unknown Host headers protects a local server from DNS rebinding.
        "TRUSTED_HOSTS": LOCAL_HOSTS + public_hosts,
        "PUBLIC": bool(public_hosts),
        # A public server must only send the login cookie over HTTPS.
        "SESSION_COOKIE_SECURE": bool(public_hosts),
    }


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=str(Path(app.instance_path) / "stridelog.sqlite"),
        TIMEZONE=os.environ.get("STRIDELOG_TIMEZONE", "Europe/London"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        **host_settings(os.environ),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    app.cli.add_command(auth.token_cli)
    app.cli.add_command(auth.password_cli)
    app.extensions["login_throttle"] = auth.LoginThrottle()
    app.register_blueprint(api.bp)
    app.register_blueprint(web.bp)
    return app
