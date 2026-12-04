"""SQLite storage."""

import json
import sqlite3
from datetime import datetime

import click
from flask import current_app, g

from .models import DEFAULT_STEP_GOAL, Point
from .stats import Profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    type TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS point (
    activity_id INTEGER NOT NULL REFERENCES activity (id) ON DELETE CASCADE,
    time TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    elevation REAL,
    accuracy REAL,
    PRIMARY KEY (activity_id, time)
);
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    height_cm REAL NOT NULL,
    weight_kg REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS goal (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    daily_steps INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS login (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS api_token (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS client_activity (
    client_id TEXT PRIMARY KEY,
    activity_id INTEGER NOT NULL REFERENCES activity (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS sensor_steps (
    activity_id INTEGER PRIMARY KEY REFERENCES activity (id) ON DELETE CASCADE,
    steps INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS stats_cache (
    activity_id INTEGER PRIMARY KEY REFERENCES activity (id) ON DELETE CASCADE,
    cache_key TEXT NOT NULL,
    result TEXT NOT NULL
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    get_db().executescript(SCHEMA)


def create_activity(name, activity_type, points=(), client_id=None):
    """Insert an activity and its points in one transaction.

    A client_id lets a client that retries get the same activity back; see
    find_client_activity.
    """
    connection = get_db()
    with connection:
        cursor = connection.execute(
            "INSERT INTO activity (name, type) VALUES (?, ?)", (name, activity_type)
        )
        if client_id is not None:
            connection.execute(
                "INSERT INTO client_activity VALUES (?, ?)",
                (client_id, cursor.lastrowid),
            )
        _insert_points(connection, cursor.lastrowid, points)
    return cursor.lastrowid


def find_client_activity(client_id):
    """Return the id of the activity created with client_id, or None."""
    row = (
        get_db()
        .execute(
            "SELECT activity_id FROM client_activity WHERE client_id = ?", (client_id,)
        )
        .fetchone()
    )
    return row["activity_id"] if row else None


def save_sensor_steps(activity_id, steps):
    connection = get_db()
    with connection:
        connection.execute(
            "INSERT OR REPLACE INTO sensor_steps VALUES (?, ?)", (activity_id, steps)
        )


def get_sensor_steps():
    """Return {activity_id: steps counted by the phone} for activities that have one."""
    rows = get_db().execute("SELECT activity_id, steps FROM sensor_steps")
    return {row["activity_id"]: row["steps"] for row in rows}


def _insert_points(connection, activity_id, points):
    # A repeated timestamp is ignored, so a client can safely retry an upload.
    cursor = connection.executemany(
        "INSERT OR IGNORE INTO point VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                activity_id,
                p.time.isoformat(timespec="microseconds"),
                p.lat,
                p.lon,
                p.elevation,
                p.accuracy,
            )
            for p in points
        ],
    )
    return max(cursor.rowcount, 0)


def add_points(activity_id, points):
    connection = get_db()
    with connection:
        return _insert_points(connection, activity_id, points)


def find_duplicate(points):
    """Return the id of an activity with the same track as points, or None.

    Times must match exactly. Positions may differ by about 10 cm, because
    exporting to GPX rounds them.
    """
    unique = {}
    for point in points:
        unique.setdefault(point.time, point)  # the first one wins, as when saving
    if not unique:
        return None
    track = [unique[time] for time in sorted(unique)]
    candidates = get_db().execute(
        "SELECT activity_id FROM point WHERE time = ? ORDER BY activity_id",
        (track[0].time.isoformat(timespec="microseconds"),),
    )
    for row in candidates.fetchall():
        saved = get_points(row["activity_id"])
        if len(saved) == len(track) and all(
            a.time == b.time and abs(a.lat - b.lat) < 1e-6 and abs(a.lon - b.lon) < 1e-6
            for a, b in zip(saved, track, strict=True)
        ):
            return row["activity_id"]
    return None


def get_activity(activity_id):
    return (
        get_db()
        .execute("SELECT * FROM activity WHERE id = ?", (activity_id,))
        .fetchone()
    )


def list_activities():
    return get_db().execute("SELECT * FROM activity ORDER BY id DESC").fetchall()


def get_points(activity_id):
    rows = get_db().execute(
        "SELECT * FROM point WHERE activity_id = ? ORDER BY time", (activity_id,)
    )
    return [
        Point(
            lat=row["lat"],
            lon=row["lon"],
            time=datetime.fromisoformat(row["time"]),
            elevation=row["elevation"],
            accuracy=row["accuracy"],
        )
        for row in rows
    ]


def count_points():
    """Return {activity_id: number of points} for activities that have points."""
    rows = get_db().execute(
        "SELECT activity_id, COUNT(*) AS total FROM point GROUP BY activity_id"
    )
    return {row["activity_id"]: row["total"] for row in rows}


def get_cached_results():
    """Return {activity_id: (cache_key, result)} for every cached activity."""
    rows = get_db().execute("SELECT * FROM stats_cache")
    return {
        row["activity_id"]: (row["cache_key"], json.loads(row["result"]))
        for row in rows
    }


def save_cached_results(results):
    """Save (activity_id, cache_key, result) tuples in one transaction."""
    connection = get_db()
    with connection:
        # Skips any activity that was deleted while we were calculating.
        connection.executemany(
            "INSERT OR REPLACE INTO stats_cache "
            "SELECT id, ?, ? FROM activity WHERE id = ?",
            [(key, json.dumps(result), ident) for ident, key, result in results],
        )


def delete_activity(activity_id):
    connection = get_db()
    with connection:
        cursor = connection.execute("DELETE FROM activity WHERE id = ?", (activity_id,))
    return cursor.rowcount > 0


def get_profile():
    row = get_db().execute("SELECT * FROM profile WHERE id = 1").fetchone()
    return Profile(row["height_cm"], row["weight_kg"]) if row else Profile()


def save_profile(profile):
    connection = get_db()
    with connection:
        connection.execute(
            "INSERT OR REPLACE INTO profile VALUES (1, ?, ?)",
            (profile.height_cm, profile.weight_kg),
        )


def get_step_goal():
    row = get_db().execute("SELECT daily_steps FROM goal WHERE id = 1").fetchone()
    return row["daily_steps"] if row else DEFAULT_STEP_GOAL


def save_step_goal(daily_steps):
    connection = get_db()
    with connection:
        connection.execute("INSERT OR REPLACE INTO goal VALUES (1, ?)", (daily_steps,))


def create_token(name, token_hash, created_at):
    connection = get_db()
    with connection:
        cursor = connection.execute(
            "INSERT INTO api_token (name, token_hash, created_at) VALUES (?, ?, ?)",
            (name, token_hash, created_at),
        )
    return cursor.lastrowid


def token_exists(token_hash):
    query = "SELECT 1 FROM api_token WHERE token_hash = ?"
    return get_db().execute(query, (token_hash,)).fetchone() is not None


def list_tokens():
    query = "SELECT id, name, created_at FROM api_token ORDER BY id"
    return get_db().execute(query).fetchall()


def delete_token(token_id):
    connection = get_db()
    with connection:
        cursor = connection.execute("DELETE FROM api_token WHERE id = ?", (token_id,))
    return cursor.rowcount > 0


def get_password_hash():
    row = get_db().execute("SELECT password_hash FROM login WHERE id = 1").fetchone()
    return row["password_hash"] if row else None


def save_password_hash(password_hash):
    connection = get_db()
    with connection:
        connection.execute(
            "INSERT OR REPLACE INTO login VALUES (1, ?)", (password_hash,)
        )


def delete_password_hash():
    connection = get_db()
    with connection:
        cursor = connection.execute("DELETE FROM login")
    return cursor.rowcount > 0


@click.command("init-db")
def init_db_command():
    """Create the database tables."""
    init_db()
    click.echo("Database ready.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    with app.app_context():
        init_db()
