"""Remember activity statistics so they are not recalculated on every page.

A cached result is used only while its key matches. The key covers everything the
result depends on, so nothing has to remember to clear the cache:

- the calculation code itself
- the profile (height and weight)
- the activity type
- the number of points, which only ever grows
"""

import hashlib
import json
from pathlib import Path

from . import db, geo, models, stats


def _fingerprint(*modules):
    digest = hashlib.sha256()
    for module in modules:
        digest.update(Path(module.__file__).read_bytes())
    return digest.hexdigest()[:16]


CODE_VERSION = _fingerprint(stats, geo, models)


def cache_key(profile, activity_type, point_count):
    return json.dumps(
        [
            CODE_VERSION,
            profile.height_cm,
            profile.weight_kg,
            activity_type,
            point_count,
        ]
    )


class ResultCache:
    """Cached results for one request, loaded with two queries in total."""

    def __init__(self):
        self.counts = db.count_points()
        self.saved = db.get_cached_results()
        self.new = []

    def get(self, row, profile):
        """Return {"started_at": ..., "stats": ...} for an activity row."""
        activity_id = row["id"]
        key = cache_key(profile, row["type"], self.counts.get(activity_id, 0))
        if activity_id in self.saved and self.saved[activity_id][0] == key:
            return self.saved[activity_id][1]

        points = db.get_points(activity_id)
        result = {
            "started_at": points[0].time.isoformat() if points else None,
            "stats": stats.compute_stats(points, profile, row["type"]).to_dict(),
        }
        # Key the result by the points actually read, in case more just arrived.
        key = cache_key(profile, row["type"], len(points))
        self.new.append((activity_id, key, result))
        return result

    def save(self):
        """Store newly calculated results. One write is much faster than many."""
        if self.new:
            db.save_cached_results(self.new)
            self.new = []
