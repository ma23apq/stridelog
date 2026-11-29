"""API tokens and the dashboard password.

A token is shown once, when it is created. Only its hash is stored, so reading
the database does not reveal a usable token. A fast hash is enough because
tokens are long random strings, unlike passwords chosen by people. The password
therefore uses a deliberately slow, salted hash.
"""

import hashlib
import secrets
import time
from datetime import UTC, datetime

import click
from flask.cli import AppGroup
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

TOKEN_PREFIX = "sl_"  # makes a leaked token easy to recognise
MAX_NAME_LENGTH = 50

MIN_PASSWORD_LENGTH = 10
MAX_FAILED_LOGINS = 5
LOCKOUT_S = 300

token_cli = AppGroup("token", help="Manage API tokens.")
password_cli = AppGroup("password", help="Manage the dashboard password.")


class LoginThrottle:
    """Pause logins after repeated failures, to slow down password guessing.

    The count is shared by all visitors and resets when the app restarts. That is
    enough for a single-user app running as one process.
    """

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.failures = []

    def is_locked(self):
        cutoff = self.clock() - LOCKOUT_S
        self.failures = [t for t in self.failures if t > cutoff]
        return len(self.failures) >= MAX_FAILED_LOGINS

    def record_failure(self):
        self.failures.append(self.clock())

    def reset(self):
        self.failures = []


def set_password(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"use at least {MIN_PASSWORD_LENGTH} characters")
    db.save_password_hash(generate_password_hash(password))


def password_matches(password):
    saved = db.get_password_hash()
    return saved is not None and check_password_hash(saved, password)


def session_marker():
    """A value that changes with the password, or None if there is no password.

    Storing it in the session means that changing the password logs everyone out.
    """
    saved = db.get_password_hash()
    return None if saved is None else hashlib.sha256(saved.encode()).hexdigest()


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(name):
    """Create a token and return (id, token). The token cannot be read again."""
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    created = datetime.now(UTC).isoformat(timespec="seconds")
    return db.create_token(name, hash_token(token), created), token


def is_authorised(header):
    """Check the value of an Authorization header."""
    scheme, _, token = (header or "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        return False
    return db.token_exists(hash_token(token))


@token_cli.command("create")
@click.argument("name")
def create_command(name):
    """Create a token for a device or script called NAME."""
    name = name.strip()
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise click.BadParameter(f"must be 1 to {MAX_NAME_LENGTH} characters")
    token_id, token = create_token(name)
    click.echo(f"Token {token_id} created. Copy it now; it will not be shown again.")
    click.echo(token)


@token_cli.command("list")
def list_command():
    """List tokens without revealing them."""
    rows = db.list_tokens()
    if not rows:
        click.echo("No tokens.")
    for row in rows:
        click.echo(f"{row['id']}  {row['name']}  created {row['created_at']}")


@token_cli.command("revoke")
@click.argument("token_id", type=int)
def revoke_command(token_id):
    """Revoke the token with number TOKEN_ID."""
    if not db.delete_token(token_id):
        raise click.ClickException(f"there is no token {token_id}")
    click.echo(f"Token {token_id} revoked.")


@password_cli.command("set")
@click.password_option(help="Asked for if not given, which keeps it out of history.")
def set_password_command(password):
    """Set or change the dashboard password."""
    try:
        set_password(password)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo("Password saved. The dashboard now asks for it.")


@password_cli.command("remove")
def remove_password_command():
    """Remove the password, leaving the dashboard open."""
    if not db.delete_password_hash():
        raise click.ClickException("no password is set")
    click.echo("Password removed. The dashboard is open to anyone who can reach it.")
