# Roadmap

Each unchecked item should become a GitHub issue, grouped by milestone.

## v0.1 Core

- [x] Flask app, SQLite storage and JSON API
- [x] GPS noise filtering and statistics
- [x] GPX import, simulator and dashboard
- [x] Tests and continuous integration workflow

## v0.2 Health features

- [x] Daily step goal and progress
- [x] Weekly step chart
- [x] Monthly chart
- [x] Personal bests
- [x] GPX export
- [x] Test coverage report

## v0.3 Ready for a phone

- [x] Cache activity statistics
- [x] Token authentication for the API
- [x] Dashboard login
- [x] HTTPS deployment guide and safe public settings
- [x] Cycling activity type

## v0.4 Android app (current)

See the [Android plan](ANDROID.md) for decisions and when each item is done.

- [x] Choose the technology (Kotlin, or a Python framework) and record why
- [x] Test the deployment guide on a live host
- [x] Build a signed APK in GitHub Actions
- [ ] Background location using a foreground service, with GPX sharing
- [x] Safe activity creation and sensor steps in the API
- [ ] Offline queue with retried uploads (built, being tested on the phone)
- [ ] Step sensor readings, compared with the distance estimate
- [ ] Test on a physical phone
- [ ] Validate the filter against real recorded walks

## v1.0 Release

- [ ] Screenshots, install guide and tagged release
