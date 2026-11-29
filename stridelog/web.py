"""Server-rendered web dashboard."""

import secrets
from datetime import date
from math import cos, radians

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import db, services
from .api import clean_details
from .gpx import parse_gpx
from .models import ValidationError, parse_number, parse_step_goal
from .simulate import simulate_walk
from .stats import Profile, filter_track

bp = Blueprint("web", __name__)


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@bp.app_context_processor
def inject_csrf_token():
    return {"csrf_token": csrf_token}


@bp.before_request
def check_csrf_token():
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400, "Your form expired. Go back, reload the page and try again.")


@bp.app_template_filter("km")
def format_km(metres):
    return f"{metres / 1000:.2f} km"


@bp.app_template_filter("duration")
def format_duration(seconds):
    if seconds is None:
        return "–"
    hours, remainder = divmod(round(seconds), 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def route_lines(segments, width=600, height=400, padding=20):
    """Project GPS segments to SVG polyline strings, keeping the true shape."""
    points = [p for segment in segments for p in segment]
    if len(points) < 2:
        return []
    squeeze = cos(radians(sum(p.lat for p in points) / len(points)))
    xs = [p.lon * squeeze for p in points]
    ys = [p.lat for p in points]
    span = max(
        (max(xs) - min(xs)) / (width - 2 * padding),
        (max(ys) - min(ys)) / (height - 2 * padding),
    )
    if span == 0:
        return []
    mid_x, mid_y = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def project(p):
        x = width / 2 + (p.lon * squeeze - mid_x) / span
        y = height / 2 - (p.lat - mid_y) / span
        return f"{x:.1f},{y:.1f}"

    return [" ".join(map(project, s)) for s in segments if len(s) > 1]


def week_chart(week):
    """Add bar heights to seven days of data, on a scale that fits the goal."""
    goal = week[-1]["step_goal"]
    peak = max(day["steps"] for day in week)
    top = max(peak, goal)
    bars = [
        day
        | {
            "label": f"{date.fromisoformat(day['date']):%a %d}",
            "height": round(day["steps"] * 100 / top, 1),
            # Label only today and the best day, to keep the chart readable.
            "show_value": index == len(week) - 1 or 0 < peak == day["steps"],
        }
        for index, day in enumerate(week)
    ]
    return {
        "bars": bars,
        "goal": goal,
        "goal_height": round(goal * 100 / top, 1),
        "total": sum(day["steps"] for day in week),
        "days_met": sum(day["goal_met"] for day in week),
    }


def record_rows(records):
    """Turn personal bests into readable table rows, skipping empty records."""
    formats = {
        "longest_distance_m": ("Longest distance", format_km),
        "longest_moving_time_s": ("Longest moving time", format_duration),
        "most_steps_in_a_day": ("Most steps in a day (est.)", "{:,}".format),
        "fastest_walk_s_per_km": (
            "Fastest walk",
            lambda pace: f"{format_duration(pace)} per km",
        ),
        "fastest_run_s_per_km": (
            "Fastest run",
            lambda pace: f"{format_duration(pace)} per km",
        ),
    }
    return [
        records[key] | {"title": title, "text": show(records[key]["value"])}
        for key, (title, show) in formats.items()
        if records[key]
    ]


@bp.get("/")
def index():
    activities = services.all_activities()
    days = services.daily_summary(activities)
    return render_template(
        "index.html",
        activities=activities,
        days=days[:7],
        today=services.today_progress(days),
        chart=week_chart(services.last_week(days)),
        records=record_rows(services.personal_bests(activities, days)),
        profile=db.get_profile(),
    )


@bp.get("/activities/<int:activity_id>")
def activity(activity_id):
    row = db.get_activity(activity_id)
    if row is None:
        abort(404)
    points = db.get_points(activity_id)
    segments = filter_track(points, row["type"])[0]
    return render_template(
        "activity.html",
        activity=services.activity_view(row, points=points),
        lines=route_lines(segments),
    )


@bp.post("/demo")
def demo():
    activity_id = db.create_activity("Simulated walk", "walk", simulate_walk())
    return redirect(url_for("web.activity", activity_id=activity_id))


@bp.post("/upload")
def upload():
    file = request.files.get("file")
    try:
        if file is None or not file.filename:
            raise ValidationError("choose a GPX file first")
        name, kind = clean_details(
            request.form.get("name") or "Imported activity",
            request.form.get("type"),
        )
        points = parse_gpx(file.read())
        existing = db.find_duplicate(points)
        if existing is not None:
            flash("This activity is already saved, so nothing was imported.")
            return redirect(url_for("web.activity", activity_id=existing))
        activity_id = db.create_activity(name, kind, points)
    except ValidationError as exc:
        flash(f"Import failed: {exc}")
        return redirect(url_for("web.index"))
    return redirect(url_for("web.activity", activity_id=activity_id))


@bp.post("/profile")
def profile():
    try:
        db.save_profile(
            Profile(
                parse_number(request.form.get("height_cm"), "height", 50, 250),
                parse_number(request.form.get("weight_kg"), "weight", 20, 350),
            )
        )
        flash("Profile saved.")
    except ValidationError as exc:
        flash(f"Profile not saved: {exc}")
    return redirect(url_for("web.index"))


@bp.post("/goal")
def goal():
    try:
        db.save_step_goal(parse_step_goal(request.form.get("daily_steps")))
        flash("Step goal saved.")
    except ValidationError as exc:
        flash(f"Step goal not saved: {exc}")
    return redirect(url_for("web.index"))


@bp.post("/activities/<int:activity_id>/delete")
def delete(activity_id):
    if not db.delete_activity(activity_id):
        abort(404)
    flash("Activity deleted.")
    return redirect(url_for("web.index"))
