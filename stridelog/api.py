"""JSON API. The future Android client will talk to these endpoints."""

import sqlite3

from flask import Blueprint, Response, jsonify, request
from werkzeug.exceptions import HTTPException

from . import auth, db, services
from .gpx import build_gpx, parse_gpx
from .models import (
    ACTIVITY_TYPES,
    ValidationError,
    parse_client_id,
    parse_number,
    parse_point,
    parse_sensor_steps,
    parse_step_goal,
)
from .stats import Profile

bp = Blueprint("api", __name__, url_prefix="/api")

MAX_POINTS_PER_REQUEST = 5000
GPX_TYPE = "application/gpx+xml"


def error(message, status):
    return jsonify(error=message), status


@bp.errorhandler(ValidationError)
def handle_validation_error(exc):
    return error(str(exc), 400)


@bp.errorhandler(HTTPException)
def handle_http_error(exc):
    return error(exc.description, exc.code)


@bp.before_request
def require_token():
    if not auth.is_authorised(request.headers.get("Authorization")):
        response, status = error("a valid API token is required", 401)
        response.headers["WWW-Authenticate"] = "Bearer"
        return response, status
    return None


def json_body():
    # Requiring a JSON content type also stops other websites posting forms here.
    if not request.is_json:
        raise ValidationError("request must use Content-Type: application/json")
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("request body must be a JSON object")
    return data


def clean_details(name, activity_type):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValidationError("name must be 1 to 100 characters")
    try:
        name.encode("utf-8")  # fails for unpaired surrogates, which JSON allows
    except UnicodeEncodeError as exc:
        raise ValidationError("name contains invalid characters") from exc
    if activity_type not in ACTIVITY_TYPES:
        raise ValidationError(f"type must be one of: {', '.join(ACTIVITY_TYPES)}")
    return name.strip(), activity_type


@bp.get("/activities")
def list_activities():
    return jsonify(activities=services.all_activities())


@bp.post("/activities")
def create_activity():
    data = json_body()
    name, kind = clean_details(data.get("name"), data.get("type", "walk"))
    client_id = parse_client_id(data.get("client_id"))
    # A repeated client_id returns the activity already made, so a retry after a
    # lost response cannot create a second one. The name and type sent now are
    # ignored in that case.
    existing = None if client_id is None else db.find_client_activity(client_id)
    if existing is None:
        try:
            activity_id = db.create_activity(name, kind, client_id=client_id)
        except sqlite3.IntegrityError:
            # Another request with the same client_id was saved first.
            existing = None if client_id is None else db.find_client_activity(client_id)
            if existing is None:
                raise
        else:
            view = services.activity_view(db.get_activity(activity_id))
            return jsonify(view), 201
    return jsonify(services.activity_view(db.get_activity(existing))), 200


@bp.get("/activities/<int:activity_id>")
def get_activity(activity_id):
    row = db.get_activity(activity_id)
    if row is None:
        return error("activity not found", 404)
    return jsonify(services.activity_view(row))


@bp.delete("/activities/<int:activity_id>")
def delete_activity(activity_id):
    if not db.delete_activity(activity_id):
        return error("activity not found", 404)
    return "", 204


@bp.post("/activities/<int:activity_id>/points")
def add_points(activity_id):
    if db.get_activity(activity_id) is None:
        return error("activity not found", 404)
    items = json_body().get("points")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_POINTS_PER_REQUEST:
        raise ValidationError(
            f"points must be a list of 1 to {MAX_POINTS_PER_REQUEST} items"
        )
    # Validate everything before saving, so a bad batch changes nothing.
    added = db.add_points(activity_id, [parse_point(item) for item in items])
    view = services.activity_view(db.get_activity(activity_id))
    return jsonify(added=added, activity=view), 201


@bp.put("/activities/<int:activity_id>/sensor-steps")
def update_sensor_steps(activity_id):
    row = db.get_activity(activity_id)
    if row is None:
        return error("activity not found", 404)
    if row["type"] == "cycle":
        raise ValidationError("rides have no steps")
    db.save_sensor_steps(activity_id, parse_sensor_steps(json_body().get("steps")))
    return jsonify(services.activity_view(db.get_activity(activity_id)))


@bp.get("/activities/<int:activity_id>/gpx")
def export_gpx(activity_id):
    row = db.get_activity(activity_id)
    if row is None:
        return error("activity not found", 404)
    points = db.get_points(activity_id)
    if not points:
        return error("activity has no points to export", 404)
    return gpx_download(row, points)


def gpx_download(row, points):
    """A response that downloads an activity as a GPX file."""
    # The file name avoids user input, so it is always safe in a header.
    filename = f"stridelog-{points[0].time:%Y-%m-%d}-{row['id']}.gpx"
    return Response(
        build_gpx(row["name"], row["type"], points),
        mimetype=GPX_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@bp.post("/import")
def import_gpx():
    if request.mimetype != GPX_TYPE:
        raise ValidationError(f"request must use Content-Type: {GPX_TYPE}")
    name, kind = clean_details(
        request.args.get("name", "Imported activity"),
        request.args.get("type", "walk"),
    )
    points = parse_gpx(request.get_data())
    existing = db.find_duplicate(points)
    if existing is not None:
        message = "this activity has already been saved"
        return jsonify(error=message, activity_id=existing), 409
    activity_id = db.create_activity(name, kind, points)
    return jsonify(services.activity_view(db.get_activity(activity_id))), 201


@bp.get("/summary")
def summary():
    return jsonify(days=services.daily_summary())


@bp.get("/records")
def records():
    activities = services.all_activities()
    days = services.daily_summary(activities)
    return jsonify(records=services.personal_bests(activities, days))


@bp.get("/months")
def months():
    return jsonify(months=services.last_months(services.daily_summary()))


@bp.get("/week")
def week():
    return jsonify(days=services.last_week(services.daily_summary()))


@bp.get("/goal")
def get_goal():
    return jsonify(daily_steps=db.get_step_goal())


@bp.put("/goal")
def update_goal():
    daily_steps = parse_step_goal(json_body().get("daily_steps"))
    db.save_step_goal(daily_steps)
    return jsonify(daily_steps=daily_steps)


@bp.get("/profile")
def get_profile():
    profile = db.get_profile()
    return jsonify(height_cm=profile.height_cm, weight_kg=profile.weight_kg)


@bp.put("/profile")
def update_profile():
    data = json_body()
    profile = Profile(
        height_cm=parse_number(data.get("height_cm"), "height_cm", 50, 250),
        weight_kg=parse_number(data.get("weight_kg"), "weight_kg", 20, 350),
    )
    db.save_profile(profile)
    return jsonify(height_cm=profile.height_cm, weight_kg=profile.weight_kg)
