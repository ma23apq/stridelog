"""Combine stored data with statistics. Shared by the API and the web pages."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from flask import current_app

from . import db
from .stats import compute_stats


def activity_view(row, profile=None, points=None):
    points = db.get_points(row["id"]) if points is None else points
    stats = compute_stats(points, profile or db.get_profile(), row["type"])
    return {
        "id": row["id"],
        "name": row["name"],
        "type": row["type"],
        "started_at": points[0].time.isoformat() if points else None,
        "stats": stats.to_dict(),
    }


def all_activities():
    """All activities, newest first; activities without points come last."""
    profile = db.get_profile()
    views = [activity_view(row, profile) for row in db.list_activities()]
    return sorted(views, key=lambda v: v["started_at"] or "", reverse=True)


def daily_summary(activities=None):
    """Totals per local calendar day, using the day each activity started."""
    zone = ZoneInfo(current_app.config["TIMEZONE"])
    days = {}
    for activity in all_activities() if activities is None else activities:
        if not activity["started_at"]:
            continue
        started = datetime.fromisoformat(activity["started_at"])
        date = started.astimezone(zone).date().isoformat()
        day = days.setdefault(
            date,
            {
                "date": date,
                "activities": 0,
                "distance_m": 0.0,
                "moving_time_s": 0.0,
                "steps": 0,
                "calories_kcal": 0.0,
            },
        )
        day["activities"] += 1
        for key in ("distance_m", "moving_time_s", "steps", "calories_kcal"):
            day[key] = round(day[key] + activity["stats"][key], 1)
    goal = db.get_step_goal()
    return [
        days[date] | goal_progress(days[date]["steps"], goal)
        for date in sorted(days, reverse=True)
    ]


def goal_progress(steps, goal):
    """Progress towards the step goal. Past days are compared with today's goal."""
    return {
        "step_goal": goal,
        "goal_percent": steps * 100 // goal,
        "goal_met": steps >= goal,
    }


def today_progress(days, now=None):
    """Steps and goal progress for the current local day, even if it is empty."""
    zone = ZoneInfo(current_app.config["TIMEZONE"])
    date = (now or datetime.now(UTC)).astimezone(zone).date().isoformat()
    steps = next((day["steps"] for day in days if day["date"] == date), 0)
    return {"date": date, "steps": steps} | goal_progress(steps, db.get_step_goal())
