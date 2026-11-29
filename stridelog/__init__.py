"""StrideLog: a local-first GPS activity tracker built with Flask."""

import os
from pathlib import Path

from flask import Flask

from . import api, auth, db, web

__version__ = "0.2.0"


def create_app(test_config=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("STRIDELOG_SECRET_KEY") or os.urandom(32),
        DATABASE=str(Path(app.instance_path) / "stridelog.sqlite"),
        TIMEZONE=os.environ.get("STRIDELOG_TIMEZONE", "Europe/London"),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        # Rejecting unknown Host headers protects a local server from DNS rebinding.
        TRUSTED_HOSTS=["localhost", "127.0.0.1", "penguin.linux.test"],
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
