# Changelog

## Unreleased

- The dashboard can be added to a phone's home screen and has bigger touch targets,
  safe-area padding and tighter spacing on small screens
- Pushing a version tag builds the signed APK and publishes it as a GitHub release
- Distance filter ignores moves smaller than 1.25 times the fix's reported accuracy,
  so standing still on a phone that reports 15 m error adds less false distance
- The activity page labels climb as approximate, since phone GPS altitude is noisy

## 0.4.0 - 2026-12-07

- Plan for the Android app
- The deployment guide is now tested on a live PythonAnywhere free account
- Android app skeleton with a signed build in GitHub Actions
- API: `client_id` makes creating an activity safe to retry, and
  `PUT /api/activities/<id>/sensor-steps` stores the phone's step count
- Android app can record a track with the screen off and share it as GPX
- Android app saves recordings on the phone and uploads them over HTTPS with retries
- Android app counts steps with the phone's step sensor and uploads the count
- Android app: "Add a test recording" saves a made-up walk, to try uploads without GPS
- Docs: results of the field walks, with the known accuracy limits
- Docs: guide to installing and using the Android app

## 0.3.0 - 2026-11-29

- **Breaking:** the API now requires a token, managed with `flask token`
- Cycling activity type with speed, calories and its own records
- Activity statistics are cached, so the dashboard loads faster
- Optional password protection for the dashboard
- Public server settings and an HTTPS deployment guide (not yet tested on a
  live host)

## 0.2.0 - 2026-11-29

- Daily step goal with progress on the dashboard and in the API
- Chart of the last seven days against the goal
- Chart of average daily steps over six months
- Personal bests on the dashboard and in the API
- Download any activity as a GPX file
- Test coverage report in continuous integration
- Fix: importing an already saved track no longer counts it twice
- Fix: a name with invalid Unicode is rejected instead of crashing the server

## 0.1.0

- GPS filtering, activity statistics and daily totals
- JSON API, GPX import, simulator and web dashboard
