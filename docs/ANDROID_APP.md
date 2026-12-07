# StrideLog Android app

The app records a walk, run or ride with the phone's GPS and sends it to your own
StrideLog server. This is version 0.4. It runs on Android
only. See the [plan](ANDROID.md) for how it was designed and what has been tested.

What it does:

- Records GPS fixes once a second, with the screen off, in a foreground service
- Counts steps with the phone's step sensor, if it has one
- Saves every recording on the phone first, so nothing is lost without a signal
- Uploads over HTTPS, and retries by itself when the connection returns
- Shares any recording as a GPX file, which works without a server

What it does not do: show maps, use any account or cloud service, track you in
the background when you have not pressed **Start**, or send anything anywhere
except the server address you type in.

## Before you start

You need a StrideLog server reachable over HTTPS. The
[deployment guide](DEPLOYMENT.md) sets one up on a free PythonAnywhere account.
The app refuses `http://` addresses, so that a token is never sent unencrypted.

On the server, create a token for the phone:

```bash
flask --app stridelog token create phone
```

The token starts with `sl_` and is shown only once. Copy it somewhere private, for
example an email to yourself. Do not post it anywhere. If it is lost or leaked,
create a new one and revoke the old one:

```bash
flask --app stridelog token list
flask --app stridelog token revoke <ID>     # use the number from the list
```

## Install

Builds come from GitHub Actions. There is no app store listing.

1. On GitHub, open the repository's **Releases** page and pick the newest release.
   Releases before 1.0 are marked **Pre-release**.
2. Download `app-release.apk` from the release's assets, on the phone or on a
   computer and then copy it across.
3. Open the APK on the phone and allow your browser or file manager to install
   apps when Android asks. Play Protect may offer to scan it first.

Builds of `main` between releases are also available. Open the **Actions** tab, then
the latest successful **Android** run, and download the `stridelog-release-apk`
artifact. It is a zip file containing `app-release.apk`, kept for 30 days, and you
need to be signed in to GitHub.

Updates install over the old version and keep your recordings and settings, as
long as the new APK comes from the same repository's builds. If Android says
**App not installed**, do not uninstall yet: uninstalling deletes the recordings
that are still on the phone. Share them as GPX files first, or open an issue with
the exact message.

Google has announced developer verification for Android apps. Check the
[plan](ANDROID.md#build-and-install) for what is known about it.

## Set up

1. Open the app and tap **Settings**.
2. Type the server address, for example `https://yourname.pythonanywhere.com`.
3. Paste the token and tap **Save**.

The token is stored on the phone encrypted with a key that never leaves it.
Android backup is switched off for the app, so the token and recordings are not
copied to Google.

## Record

1. Tap **Walk**, **Run** or **Ride**, then **Start**.
2. Allow **precise** location when asked. Allow notifications and physical
   activity too. Location is needed. The other two are optional: without them
   recording works, but the notice is missing or there are no sensor steps.
3. Wait until the screen says points are arriving. GPS needs a view of the sky and
   can take a minute to find a position, and indoors it may never find one.
4. Put the phone in a pocket. The screen can be off.
5. Tap **Stop** at the end of the walk. Stopping late adds distance while you
   stand still, so stop as soon as you arrive.

The recording then uploads by itself. Its row in the list says **Waiting to
upload**, **Uploaded**, or the reason it failed. **Share GPX** exports the file and
**Delete** removes it from the phone, not from the server.

## If something goes wrong

| What you see | What to do |
| ------------ | ---------- |
| "The server refused the token" | The token was revoked or mistyped. Paste a new one in Settings and tap **Save**. Waiting recordings upload by themselves. |
| Stays on "Waiting to upload" | There is no connection, or the server is down. It retries by itself. |
| "Waiting for a GPS signal" | Go outside. GPS does not work well indoors. |
| Recording stops with the screen off, or the notification is missing | Some phone makers stop background apps. Set the app's battery use to **Unrestricted** in the phone's app settings. On the Infinix Smart 8 this fixed a missing lock-screen notification and a 38 minute screen-off walk had no gap over 2 seconds. Other phones may differ. |

To try an upload without walking, open **Settings** and tap **Add a test
recording**. It saves a made-up walk with made-up steps. Delete it from the
dashboard afterwards.

## Accuracy

The numbers come from a phone's GPS, which is not a surveyor's tool. From the
first real walks on one budget phone:

- On a route of about 2.9 km (from a map), one walk measured 2% above it, which
  meets the 5% target, and the same route on another day measured more than 5%
  high. Accuracy depends on the day: a weak GPS signal and long stops make it worse.
  Only two walks on one phone have been checked.
- Standing still still adds a little distance. Press **Stop** when you arrive.
- Elevation gain is approximate and can be far too high. The phone's GPS
  altitude is noisy.
- The step sensor matched a hand count of 100 steps.

The results are in the [plan](ANDROID.md). Treat the figures as good for trends,
not for records.

## Privacy

Everything stays on the phone and your own server. There are no analytics, no
advertising and no third-party map service. The app asks for precise location,
notifications, physical activity and internet access, and nothing else. It does
not ask for background location ("Allow all the time"): recording runs while the
visible notification is showing.
