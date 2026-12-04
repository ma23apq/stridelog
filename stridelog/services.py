"""Combine stored data with statistics. Shared by the API and the web pages."""

from calendar import monthrange
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from flask import current_app

from . import db
from .cache import ResultCache

# Short activities give unreliable average pace, so they cannot set a pace record.
MIN_PACE_RECORD_M = 1000
MIN_RIDE_RECORD_M = 5000


def _view(row, profile, cache, sensor_steps):
    details = {
        "id": row["id"],
        "name": row["name"],
        "type": row["type"],
        # Counted by the phone, so it is not part of the cached calculation.
        "sensor_steps": sensor_steps.get(row["id"]),
    }
    return details | cache.get(row, profile)


def activity_view(row):
    cache = ResultCache()
    view = _view(row, db.get_profile(), cache, db.get_sensor_steps())
    cache.save()
    return view


def all_activities():
    """All activities, newest first; activities without points come last."""
    profile = db.get_profile()
    rows = db.list_activities()
    cache = ResultCache()
    sensor_steps = db.get_sensor_steps()
    views = [_view(row, profile, cache, sensor_steps) for row in rows]
    cache.save()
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


def local_today(now=None):
    zone = ZoneInfo(current_app.config["TIMEZONE"])
    return (now or datetime.now(UTC)).astimezone(zone).date()


def today_progress(days, now=None):
    """Steps and goal progress for the current local day, even if it is empty."""
    date = local_today(now).isoformat()
    steps = next((day["steps"] for day in days if day["date"] == date), 0)
    return {"date": date, "steps": steps} | goal_progress(steps, db.get_step_goal())


def last_week(days, now=None):
    """The seven local days ending today, oldest first. Empty days count as zero."""
    today = local_today(now)
    steps = {day["date"]: day["steps"] for day in days}
    goal = db.get_step_goal()
    week = []
    for offset in range(6, -1, -1):
        date = (today - timedelta(days=offset)).isoformat()
        count = steps.get(date, 0)
        week.append({"date": date, "steps": count} | goal_progress(count, goal))
    return week


def personal_bests(activities, days):
    """Best results so far. A record is None until something qualifies for it.

    A tie keeps the earlier result, because that is when the record was set.
    """
    zone = ZoneInfo(current_app.config["TIMEZONE"])
    moved = sorted(
        (a for a in activities if a["stats"]["distance_m"] > 0),
        key=lambda a: (a["started_at"], a["id"]),
    )

    def record(activity, key):
        if activity is None:
            return None
        started = datetime.fromisoformat(activity["started_at"])
        return {
            "value": activity["stats"][key],
            "activity_id": activity["id"],
            "name": activity["name"],
            "date": started.astimezone(zone).date().isoformat(),
        }

    # Rides are much longer than walks, so they have records of their own.
    on_foot = [a for a in moved if a["type"] != "cycle"]
    rides = [a for a in moved if a["type"] == "cycle"]

    def most(key, group):
        return record(max(group, key=lambda a: a["stats"][key], default=None), key)

    def fastest(kind, minimum=MIN_PACE_RECORD_M):
        eligible = (
            a
            for a in moved
            if a["type"] == kind and a["stats"]["distance_m"] >= minimum
        )
        best = min(eligible, key=lambda a: a["stats"]["pace_s_per_km"], default=None)
        return record(best, "pace_s_per_km")

    active_days = sorted((d for d in days if d["steps"] > 0), key=lambda d: d["date"])
    best_day = max(active_days, key=lambda d: d["steps"], default=None)
    return {
        "longest_distance_m": most("distance_m", on_foot),
        "longest_moving_time_s": most("moving_time_s", on_foot),
        "most_steps_in_a_day": best_day
        and {"value": best_day["steps"], "date": best_day["date"]},
        "fastest_walk_s_per_km": fastest("walk"),
        "fastest_run_s_per_km": fastest("run"),
        "longest_ride_m": most("distance_m", rides),
        "fastest_ride_s_per_km": fastest("cycle", MIN_RIDE_RECORD_M),
    }


def last_months(days, now=None, count=6):
    """Average daily steps for recent calendar months, oldest first.

    Days without activity count as zero. The current month is averaged over the
    days so far, including today.
    """
    today = local_today(now)
    goal = db.get_step_goal()
    months = []
    for offset in range(count - 1, -1, -1):
        years_back, month_index = divmod(today.month - 1 - offset, 12)
        first = date(today.year + years_back, month_index + 1, 1)
        current = offset == 0
        length = today.day if current else monthrange(first.year, first.month)[1]
        last = first.replace(day=length)
        total = sum(
            day["steps"]
            for day in days
            if first.isoformat() <= day["date"] <= last.isoformat()
        )
        average = total // length
        months.append(
            {
                "month": f"{first:%Y-%m}",
                "total_steps": total,
                "days": length,
                "average_steps": average,
            }
            | goal_progress(average, goal)
        )
    return months
