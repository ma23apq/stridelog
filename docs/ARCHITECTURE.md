# Architecture

```
GPX file / JSON API / simulator
            |
      models.py   validate input
            |
        db.py     store raw points in SQLite
            |
      stats.py    filter noise, compute statistics
            |
     services.py  activity and daily views (via cache.py)
        /      \
    api.py    web.py
```

## Decisions

- **Raw points are stored, and statistics are derived from them.** Better
  filtering then improves old activities too.
- **Statistics are cached** the first time they are read. The cache key includes
  the calculation code, profile, activity type and point count, so a change to
  any of them causes a recalculation without explicit clearing.
- **A timestamp is unique within an activity.** A client can retry an upload
  without creating duplicates.
- **Sensor steps are stored apart from the estimate.** The phone's count is not
  used in daily totals until real walks show which is more accurate. Both are
  shown, so they can be compared.
- **Creating an activity can be repeated safely.** An optional client-made
  `client_id` maps to the activity, so a retry after a lost response returns the
  same one.
- **No external map service.** Routes are drawn as SVG, so no location data
  leaves the machine.
- **SQLite and no ORM.** One file, nothing to administer.

## Distance filter

1. Discard fixes with reported accuracy worse than 30 m.
2. Discard jumps faster than the activity allows (plus 12 m of scatter). After
   three in a row, trust the new position without counting the jump.
3. Start a new segment after more than 120 s of silence.
4. Average each position over up to 5 s either side (3 s for cycling).
5. Count movement only once it is at least 6 m from the last counted position,
   and at least 1.25 times that fix's reported accuracy. A phone that reports 15 m
   of error therefore needs a move of about 19 m, so wandering on the spot adds
   nothing. The cost is that sharp corners are cut a little more.

Steps are distance divided by stride length (0.415 x height walking, 0.65 x
height running). Calories use the ACSM level-ground walking and running equations.

Cycling counts no steps and allows speeds up to 25 m/s before a fix is treated
as a jump. Its calories use the speed bands of the
[2024 Adult Compendium of Physical Activities](https://pacompendium.com/bicycling/)
(codes 01010 to 01060), applied to the average speed. Hills, wind, drafting and
electric assistance are not considered.

## Measured accuracy

Simulated 1.4 m/s walking, mean of 30 runs. Noise is independent random error on
each axis. Real GPS error is correlated over time, so these results do not show
real-world accuracy.

| Noise | Interval | Smooth loop | 100 m street corners | Drift in 10 min still |
| ----- | -------- | ----------- | -------------------- | --------------------- |
| 0 m   | 1 s      | -0.0%       | -3.7%                | 0 m                   |
| 0 m   | 5 s      | -0.0%       | -4.6%                | 0 m                   |
| 3 m   | 1 s      | +0.7%       | -2.4%                | 3 m                   |
| 3 m   | 5 s      | +1.7%       | -2.7%                | 11 m                  |
| 5 m   | 1 s      | +2.7%       | -0.1%                | 17 m                  |
| 5 m   | 5 s      | +4.6%       | +0.6%                | 76 m                  |

Real walks, Android app, one budget phone (details in [ANDROID.md](ANDROID.md)), over
a route of about 2.9 km from a map. Before the accuracy rule in step 5, one walk
measured 2% above the map figure and the other about 17% above it (not counting 10
minutes standing at home). With the rule, they measured 2% below and about 5% above.
The factor of 1.25 was chosen on these two walks, so it is a fit to one route and one
phone, not a proven setting. A synthetic route with 100 m street corners and a
reported accuracy of 15 m lost about 3 percentage points more distance than before,
from cut corners. Elevation gain was far too high on both walks. A third walk on a
different route of about 2.09 km measured 2% below with the rule and 1% below without
it, so that walk neither supports nor disproves the factor.

Known limits: smoothing cuts sharp corners, drift grows with noise, and a pause
longer than 120 s with no data drops the distance across the gap.

Simulated 6 m/s cycling with 3 m noise, mean of 10 to 20 runs:

| Interval | Smooth loop | 100 m street corners | Drift in 10 min still |
| -------- | ----------- | -------------------- | --------------------- |
| 1 s      | +0.3%       | -6.8%                | 5 m                   |
| 5 s      | +1.0%       | -4.1%                | 154 m                 |

With a 5 s window, the corner loss was 11% to 15%. The narrower window keeps more
of each corner, but a long stop recorded every 5 s adds more false distance.
