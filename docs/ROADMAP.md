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

## v0.4 Android app (released 7 December 2026)

See the [Android plan](ANDROID.md) for decisions and when each item is done.

- [x] Choose the technology (Kotlin, or a Python framework) and record why
- [x] Test the deployment guide on a live host
- [x] Build a signed APK in GitHub Actions
- [x] Background location using a foreground service, with GPX sharing
- [x] Safe activity creation and sensor steps in the API
- [x] Offline queue with retried uploads
- [x] Step sensor readings, compared with the distance estimate (100 steps matched a hand count)
- [x] Test on a physical phone
- [x] Validate the filter against real recorded walks (one walk 2% above a known route, another more than 5% high; elevation unreliable)

## v0.5 Accuracy and polish (next)

- [x] Compare the app's distance with a route of known length, several times (three
      walks, two routes: 2% below, 2% below and 5% to 8% above; see ANDROID.md)
- [x] Reduce false distance while standing still: moves smaller than 1.25 times the fix
      accuracy are ignored (chosen on two walks of one route; check it again)
- [x] Label elevation gain as approximate (a better source such as a barometer is still open)
- [x] Dashboard installable on a phone, with a layout for small screens
- [ ] Dashboard screens inside the Android app (needs read-only API endpoints and charts)
- [ ] Count 500 steps by hand and compare with the sensor (on 7 December the sensor
      counted 3,437 against an estimate of 4,032; decide which feeds daily totals)
- [ ] Measure battery use over an hour
- [x] Publish the APK as a GitHub Release (by tagging; first run pending)

## v1.0 Release

- [ ] Screenshots, install guide and tagged release
