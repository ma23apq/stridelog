# Android app plan (v0.4)

Written on 1 December 2026. No app code exists yet. Update this file when a
decision changes.

## Goal

Record a real walk, run or ride on an Android phone with the screen off, upload
it to StrideLog over HTTPS, and compare the phone's step sensor with the
distance-based estimate.

Test phone: Infinix Smart 8 (X6525), Android 13. Its
[specification](https://www.gsmarena.com/infinix_smart_8-12642.php) lists GPS, an
accelerometer, a proximity sensor and a compass, but no step counter. The app
shows whether a step counter was found, so milestone 6 may not be possible on
this phone; the check is done on the phone itself.

## Decisions

| Topic | Choice | Reason and cost |
| ----- | ------ | --------------- |
| Language | Kotlin | Android documents background location for it directly. Adds a second language. |
| Server | PythonAnywhere | Uploads work on any network over HTTPS. Location history is stored on a third-party server. |
| Screens | Jetpack Compose | Android's modern UI toolkit. |
| Location | Android `LocationManager`, GPS provider | No Google Play services dependency. May use more battery than Google's fused provider. |
| Phone storage | SQLite through `SQLiteOpenHelper` | Few dependencies, like the server. |
| Uploads | WorkManager and `HttpsURLConnection` | Retries survive an app restart. |
| Oldest Android | 10 (API 29) | One permission model for step counting. Newest stable target at setup. |
| Code location | `android/` in this repository | One issue list and one roadmap. |

Python was considered. On 1 December 2026 the
[Flet location page](https://flet.dev/docs/services/geolocator/) listed
permissions but did not describe tracking with the screen off, and the
[Kivy background service page](https://github.com/kivy/kivy/wiki/Background-Service-using-P4A-android.service)
was last edited in 2021. This is not proof that Python cannot do it. BeeWare was
not evaluated.

## Scope

In v0.4:

- Start and stop a walk, run or ride
- Recording that continues with the screen off, with a visible notification
- Walks saved on the phone first, then uploaded, with retries
- Step sensor count for each walk and run
- Settings for the server address and API token
- Share a recording as a GPX file, including accuracy in StrideLog's GPX
  extension so imports are filtered correctly

Not in v0.4: maps, pause, automatic activity detection, statistics calculated on
the phone, the Play Store and an iPhone app.

## How it fits together

```
Android phone                                   PythonAnywhere
  screen        start / stop                      Flask API
  service       GPS fix about once a second           |
  database      points and step readings            SQLite
  uploader  ------------- HTTPS + token ------->      |
                                                   dashboard  <-- any browser
```

The server stays the only place that filters points and calculates statistics, so
improving `stats.py` also improves old recordings.

## Permissions

| Permission | Why | If refused |
| ---------- | --- | ---------- |
| Precise location (requested with approximate) | GPS fixes | Recording is disabled. Approximate fixes would fail the 30 m filter. |
| Foreground service and its location type | Keep recording in the background | Declared in the app, no prompt |
| Notifications (Android 13) | Show the recording notice | Recording still works; the notice is missing from the drawer |
| Physical activity | Step sensor | Walks are recorded without sensor steps |
| Internet | Upload | Declared in the app, no prompt |

Background location ("Allow all the time") is not requested. Recording starts
from the visible app and runs as a location foreground service. See Android's
[location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions),
[service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
and
[notification permission](https://developer.android.com/develop/ui/views/notifications/notification-permission).

## Server changes

Both are added with tests before the app needs them. Each uses a new table, so
existing databases need no migration.

1. **Safe retry when creating an activity.** `POST /api/activities` accepts an
   optional `client_id` (a UUID made by the phone). Repeating it returns the
   existing activity with status 200 instead of creating a second one. Point
   uploads are already safe to repeat.
2. **Sensor steps.** `PUT /api/activities/<id>/sensor-steps` with
   `{"steps": 1234}`. The activity page shows it beside the estimate. Daily totals
   keep using the estimate until real walks show which is better.

## Upload rules

After **Stop**: create the activity, send points in batches of 500, then send
sensor steps. The phone keeps the recording until the user deletes it.

| Result | Action |
| ------ | ------ |
| No network or server error (5xx) | Retry with increasing delays |
| 401 | Stop and ask the user to check the token |
| 404 for a created activity | It was deleted on the server; do not recreate it |
| Other 4xx | Mark as failed and show the message; keep the data |

## Step sensor

Android's step counter reports the
[total since the phone restarted](https://developer.android.com/health-and-fitness/fitness/basic-app/read-step-count-data).
The app saves readings during a recording and uses the difference. If the phone
restarts, or has no step sensor, the walk has no sensor count. Rides never do.

## Privacy and security

- The app accepts only `https://` server addresses.
- The token is encrypted with a key held in the Android Keystore, and Android
  backup is switched off for the app.
- Logs never contain coordinates or the token.
- Real recordings, GPX files, screenshots of routes, signing keys and passwords
  are never committed.
- Revoke a lost phone's token: find its number with
  `flask --app stridelog token list`, then run
  `flask --app stridelog token revoke NUMBER`.

## Build and install

Android Studio is not used: the Chromebook's Linux disk is small. GitHub Actions
runs the unit tests and lint, then builds the APK with
[`gradle/actions/setup-gradle`](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md).

- Android only updates an installed app if the new APK is
  [signed with the same certificate](https://developer.android.com/studio/publish/app-signing).
  Create one key, keep a private backup, and store it as encrypted GitHub Actions
  secrets. Add `*.jks`, `*.keystore` and `keystore.properties` to `.gitignore`
  before creating it. Pull requests from forks get no secrets.
- Releases are published as GitHub pre-releases. On the phone, download the APK
  and allow the browser to install it. To make one: set `versionName` in
  `android/app/build.gradle.kts` and `__version__` in `stridelog/__init__.py`, add a
  `## X.Y.Z - date` section to `CHANGELOG.md`, merge that, then run
  `git tag vX.Y.Z` and `git push origin vX.Y.Z`. The workflow refuses a tag that is
  not on `main`, or whose number does not match `versionName` or the changelog, then
  builds the signed APK and creates the release with the changelog section as notes.
- Google's
  [developer verification](https://developer.android.com/blog/posts/android-developer-verification-rolling-out-to-all-developers-on-play-console-and-android-developer-console)
  was scheduled to start on 30 September 2026 in Brazil, Indonesia, Singapore
  and Thailand, and to reach other countries in 2027 or later. Google says
  unregistered apps can still be installed through ADB or an advanced option, and
  offers free limited accounts (up to 20 devices). Check again before v1.0.

## iPhone

There is no iPhone app in this plan. With a free Apple account, installing your
own app needs [Xcode](https://developer.apple.com/support/compare-memberships),
which runs on a Mac, and the install expires after seven days. The iPhone can open the dashboard
in its browser. It can also record the same walk in another app that exports GPX,
as a second opinion.

## Milestones

One issue and one pull request each, in this order.

| # | Work | Done when |
| - | ---- | --------- |
| 1 (done) | Deploy the server using [the guide](DEPLOYMENT.md) | The dashboard opens on the phone over HTTPS, a token request succeeds, and the guide is corrected |
| 2 (done) | App skeleton, signing and CI | A signed APK from GitHub installs, and a second build updates it (checked when milestone 3 installs over it) |
| 3 (done) | Recording service and GPX sharing | A 30 minute screen-off walk has no gap over 10 seconds |
| 4 (done) | Server changes above | Tests cover repeated creation and sensor steps; live server updated |
| 5 (done) | Settings and uploads | A walk recorded offline uploads once after reconnecting, with no duplicate |
| 6 (done) | Step sensor | Sensor and estimated steps appear on the activity page |
| 7 (done) | Field testing and release 0.4.0 | The checks below are recorded in this file |

## Testing

Automatic, in CI: batching, retry decisions, upload payloads and step differences
as plain Kotlin unit tests; server changes with `pytest`.

By hand, on the phone: refused permissions, screen off, app swiped away,
aeroplane mode, restart during a recording, and battery used in an hour.

Real walks (publish only totals and percentages, never routes or place names):

1. A route of independently known length, at least three times. Proposed target:
   distance within 5%.
2. A hand count of 500 steps, compared with the sensor and the estimate. Set the real
   height in the dashboard profile first, since the estimate depends on it.
3. Ten minutes standing still, to measure false distance.

## Milestone 3 test checklist

Run these on the phone and record the results as totals only.

1. Install the new build over the old one without uninstalling. The build number
   goes up and the app opens.
2. Refuse location, then allow it. Recording only starts once precise location is
   allowed.
3. Record 30 minutes of walking with the screen off. Share the GPX file, import
   it into the server and check there is no gap over 10 seconds.
4. Swipe the app away from recent apps during a recording. Note whether the
   notification stays and points keep arriving.
5. Record for an hour and note the battery used.

Phone makers often stop background apps to save battery. On Infinix, one
[third-party guide](https://www.salestrail.io/knowledge-base/infinix-devices)
names **Settings > Apps Management > Auto-start Management** and setting the
app's battery use to **Unrestricted**. This is not yet confirmed for this phone
or this app. Write the settings that work here once tested.

## First real walk (4 December 2026)

Totals only. The route is not published.

- 387 points in 391 seconds, with no gap longer than 2 seconds and a median gap of
  1 second. The phone was probably in a pocket with the screen off for most of it,
  but this was not checked, and it was shorter than the 30 minute test.
- The phone reported an accuracy of exactly 15.0 m for 292 of the 387 points, so
  on this phone the accuracy value tells us little. It is below the 30 m filter
  limit, so no points were wrongly dropped.
- StrideLog's filter measured 406 m against 433 m for the raw path (6% less, which
  is the start-up jitter and standing still). The true length was not measured, so
  accuracy against the 5% target is still unknown.
- The estimate was 576 steps. Elevation gain came out at 41.5 m, with the altitude
  moving between about 59 m and 89 m. The area has real hills, so this may be
  right; it needs a known climb to check.

## Long walk (6 December 2026)

Totals only. The route is not published. The phone had the screen off and Wi-Fi off
for the walk, and recording kept going.

- 3,547 points over 63 minutes. About 10 of those minutes were spent at home before
  the recording was stopped, so the walk itself was about 53 minutes.
- **The 10 second gap check was not met.** There were 4 gaps over 5 seconds, the
  longest 123 seconds and one of 59 seconds, all between minutes 33 and 41. Points
  kept arriving afterwards, so the app was not stopped. In the same minutes 86 to 99%
  of fixes sat at the 15 m accuracy cap, which points to a weak GPS signal in
  built-up streets, but this is not proven. The battery setting was not
  **Unrestricted** on this walk; see the walk on 7 December.
- The lock screen showed no notification.
- Distance: 4,585 m raw and 3,579 m after the filter, against about 2.9 km (1.8 miles)
  for the shortest route on a map. The walk on 7 December covered the same route and
  came out much closer (see below), so this one was more than 5% high and the cause is
  not known. The weak signal, the gaps and the long wait at home are the candidates.
- Standing still at home for the last 10 minutes, with every point within 25 m, the
  filter still added 164 m (raw 409 m). Ignoring moves smaller than the fix accuracy
  would cut this to 88 m but also lowers the whole walk to 3,270 m. Not changed until
  a route of known length shows which is right.
- Elevation gain came out at 774 m, with the altitude running from 14 m to 126 m.
  That cannot be right for this area, and heavier smoothing still left over 400 m.
  The phone's GPS altitude is not good enough, so treat elevation gain from this
  phone as approximate.
- The sensor step count matched a hand count of 100 steps.

## Second long walk (7 December 2026)

Totals only. The same route as 6 December, which a map app puts at 1.8 miles (about
2.9 km). The phone's battery setting was **Unrestricted**, Wi-Fi was off and GPS was on,
and the screen was off for most of the walk.

- 2,242 points over 37.9 minutes. **No gap longer than 2 seconds**, so the 10 second
  gap check is met.
- The notification showed on the lock screen. On 6 December it did not, so with this
  phone the battery setting is the likely cause, but only one walk was done each way.
- Swiping the app away from recent apps did not stop recording: points kept arriving.
- The recording uploaded and appeared on the dashboard.
- Distance: 3,316 m raw and 2,962 m after the filter, which is about 2% above the map's
  2.9 km. A figure of "1.8 miles" is rounded, so the true route could be 2.82 to 2.98
  km, which puts the error between -0.6% and +5%. That meets the 5% target on this walk.
- 70% of fixes were at the 15 m accuracy cap and 1 point was dropped as a jump.
- Elevation gain came out at 448 m, with altitudes running from 15 m to 133 m. Wrong
  again, so elevation gain from this phone stays approximate.

What this means: recording and uploading work. Distance was close on one walk and
more than 5% high on the other, over the same route, so accuracy depends on
conditions and one good result is not a guarantee. Battery use was not measured.

## Milestone 5 test checklist

No GPS fix indoors? In Settings, **Add a test recording** saves a made-up 2 minute
walk (it never uses the phone's location). Use it for steps 2 to 5, then delete the
test activity on the dashboard.

1. Settings: save the server address (HTTPS only) and a token. A wrong address
   such as `http://` is refused.
2. Turn on aeroplane mode, record and stop. The recording shows "Waiting to
   upload". Turn the network on. It uploads within a few minutes and shows
   "Uploaded", and the dashboard shows one new activity.
3. An uploaded recording offers no **Upload** button. Delete the
   recording on the phone and check the server's copy is untouched.
4. Revoke the token on the server, record again and check the message says the
   token was refused. Create a new token and press **Upload**.
5. Stop the app from recent apps while an upload is waiting. It still uploads
   later.

## Milestone 5 result (4 December 2026)

Passed on the Infinix Smart 8: an update installed over the previous build, a made-up
recording made with Wi-Fi off waited, uploaded once Wi-Fi was back, and appeared on
the dashboard once. Two earlier attempts to update had failed ("App not installed")
and needed an uninstall, with the signing certificate identical; the cause was not
found. If it happens again, read the real error with `adb install -r`.

## Milestone 6 test checklist

1. Allow **Physical activity** when asked. Refusing it must not stop recording.
2. Walk 100 steps outdoors and count them by hand. Note the sensor count shown while
   recording and in the list afterwards.
3. Walk 500 steps counted by hand and compare the sensor, the estimate and your count.
4. Upload it. The activity page shows **Steps (phone sensor)** beside the estimate.
5. The made-up test recording uploads 200 made-up sensor steps, so the upload path can
   be checked indoors.

Android's counter is the total since the phone restarted, so the app keeps the
difference between the first and last reading. The first step may be missed. If the
phone restarts during a recording, the sensor count is dropped.

## After the distance and climb changes (7 December 2026)

The server was updated and the dashboard recalculated both walks, matching a
calculation from the GPX files. Against the map's 2.9 km:

| Walk | Dashboard distance | Climb |
| ---- | ------------------ | ----- |
| 6 December (includes about 10 minutes standing at home) | 3.13 km, about 8% above | 561 m |
| 7 December | 2.84 km, about 2% below | 358 m |

Without the time at home, 6 December comes to about 3.04 km, about 5% above. Climb is
still far too high on both, so it is labelled "Climb (approx.)".

Steps on 7 December: the phone's sensor counted 3,437 and the distance-based estimate
was 4,032, which is 17% higher. The sensor implies a step of about 0.83 m. The estimate
uses 0.415 times the profile height (0.71 m at the default 170 cm). Neither has been
checked against a hand count of the whole walk, and the profile height had not been
checked, so daily totals keep using the estimate. Decide after a 500 step hand count.

## Walk on a second route (8 December 2026)

Totals only. A different route from the 6 and 7 December walks, which a map app puts at
1.3 miles (about 2.09 km). The phone was in a pocket and the recording started and
stopped as the walk did, with no waiting for the GPS to settle.

- 1,362 points over 23 minutes. The largest gap between points was 2.8 seconds.
- Dashboard distance 2,046 m, which is 2% below the map figure. A figure of "1.3 miles"
  is rounded, so the true route could be 2.01 to 2.17 km and the error between +1.8%
  and -5.7%. Raw distance was 2,490 m.
- The accuracy rule made almost no difference here. The distance without it would have
  been 2,064 m, so this walk shows the rule does no harm, not that it helps.
- 45 of the 61 jumps above walking speed fell in the first two minutes, while the phone
  settled on a position. The server filter handles most of them. Fixes were at the 15 m
  accuracy cap 28% of the time.
- Climb came out at 355 m, with altitudes from -23 m to 145 m. Wrong again.
- Steps: the phone's sensor counted 2,766 and the estimate was 2,900, which is 5% higher.
  On 7 December the estimate was 17% higher. The sensor-implied step was 0.74 m here and
  0.83 m on 7 December, so either the stride varied or the sensor missed steps on one of
  those days. A hand count is still needed to say which.

## Revoked token check (6 December 2026)

After the phone's token was revoked on the server, a test recording showed "the server
refused the token". Saving a new token in Settings uploaded the waiting recording by
itself, once, with no duplicate.

## Risks

| Risk | Response |
| ---- | -------- |
| The phone maker's battery saving stops recording | Test in milestone 3; document the setting needed |
| There is no local Android build | CI compiles every change; expect fix-up commits in early milestones |
| No computer debugger on the phone | Keep a shareable app log without personal data; try wireless debugging if needed |
| The free web app expires monthly | Extend it from the PythonAnywhere Web tab; unsent walks stay on the phone |
| Real GPS behaves unlike the simulator | Keep raw points and tune `stats.py` after milestone 7 |
