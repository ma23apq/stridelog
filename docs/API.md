# API

Responses are JSON, except the GPX download. Errors look like `{"error": "message"}`.

## Authentication

Every `/api` request needs a token, or it returns 401:

```
Authorization: Bearer <token>
```

Manage tokens from the project folder:

```bash
flask --app stridelog token create phone   # shown once, so copy it
flask --app stridelog token list
flask --app stridelog token revoke 1
```

## Endpoints

| Method | Path | Body | Success |
| ------ | ---- | ---- | ------- |
| GET    | `/api/activities` | | 200 |
| POST   | `/api/activities` | `{"name": "Walk", "type": "walk", "client_id": "<uuid>"}` | 201, or 200 if `client_id` was used before |
| GET    | `/api/activities/<id>` | | 200 |
| DELETE | `/api/activities/<id>` | | 204 |
| PUT    | `/api/activities/<id>/sensor-steps` | `{"steps": 1234}`, 0 to 1000000 | 200 |
| GET    | `/api/activities/<id>/gpx` | | 200, GPX file |
| POST   | `/api/activities/<id>/points` | `{"points": [...]}`, 1 to 5000 | 201 |
| POST   | `/api/import?name=&type=` | GPX, `Content-Type: application/gpx+xml` | 201 |
| GET    | `/api/summary` | | 200 |
| GET    | `/api/week` | | 200 |
| GET    | `/api/months` | | 200 |
| GET    | `/api/records` | | 200 |
| GET    | `/api/goal` | | 200 |
| PUT    | `/api/goal` | `{"daily_steps": 8000}`, 100 to 100000 | 200 |
| GET    | `/api/profile` | | 200 |
| PUT    | `/api/profile` | `{"height_cm": 170, "weight_kg": 70}` | 200 |

The activity `type` is `walk`, `run` or `cycle`. Rides always have 0 steps.

`client_id` is optional. A client that makes a random UUID for each recording and
sends it on every attempt gets the same activity back if the first response was
lost, instead of a second activity. A repeat returns 200 and the original name and
type. Deleting an activity frees its `client_id`.

`sensor-steps` stores the step count the phone's sensor measured. It appears as
`sensor_steps` (`null` until sent) and on the activity page beside the estimate.
Sending it again replaces it, and rides are rejected. It does not change the
estimated steps or the daily totals.

Each day in `/api/summary` includes `step_goal`, `goal_percent` and `goal_met`,
measured against the current goal.

`/api/week` lists the seven days ending today, including days with no steps.

`/api/records` returns personal bests. A record is `null` until something
qualifies. Longest distance and time cover walks and runs; rides have separate
records. Pace records need at least 1 km (5 km for rides), and a tie keeps the
earlier result.

Importing a track that is already saved returns 409 with the existing
`activity_id`.

`/api/months` gives the average daily steps for the last six calendar months.

A point needs `lat`, `lon` and an ISO 8601 `time` with a timezone. `elevation`
and `accuracy` (both metres) are optional. Phone GPS altitude is noisy, so
`elevation_gain_m` is approximate: on a phone with a poor altitude signal it can be
several times too high, and the activity page labels it "Climb (approx.)".

```bash
read -rs TOKEN   # paste the token and press Enter; it stays out of your history

curl -X POST http://localhost:5000/api/activities \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name": "Walk"}'

curl -X POST http://localhost:5000/api/activities/1/points \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"points": [{"lat": 51.319, "lon": -0.559, "time": "2026-11-28T10:00:00Z"}]}'
```
