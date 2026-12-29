# StrideLog

[![CI](https://github.com/ma23apq/stridelog/actions/workflows/ci.yml/badge.svg)](https://github.com/ma23apq/stridelog/actions/workflows/ci.yml)

A local-first GPS activity tracker built with Python and Flask. It turns GPS
points into distance, pace, estimated steps and calories, and keeps your location
history on your own machine.

**Status: early development (v0.4).**
Activities come from GPX files, the JSON API, the built-in simulator or the
[Android app](docs/ANDROID_APP.md), which records walks with the screen off and
uploads them to your own server. See the [roadmap](docs/ROADMAP.md).

## Screenshots

Both screenshots use simulated walks, not real location data.

| Dashboard | Activity |
| --------- | -------- |
| ![Dashboard with step goal and seven-day chart](docs/images/dashboard.png) | ![Activity statistics and route](docs/images/activity.png) |

## Features

- Import GPX files from other GPS apps and watches, and export your own
- Noise filtering for inaccurate fixes, GPS jumps and standing-still drift
- Walks, runs and bike rides
- Distance, moving time, pace or speed, climb, estimated steps and calories
- Daily totals, route drawing and a simulated walk for demos
- Adjustable daily step goal with progress
- Seven-day and six-month step charts
- Personal bests for distance, time, daily steps and pace
- JSON API with token authentication
- [Android app](docs/ANDROID_APP.md) that records walks with the screen off and uploads them
- Optional password for the dashboard
- Dashboard works on a phone and can be added to the home screen (see below)
- No third-party map or analytics services

## Quick start

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
flask --app stridelog run
```

Open <http://localhost:5000> and press **Add a simulated walk**.

### On a Chromebook

1. Turn on Linux in **Settings** (search for "Linux").
2. In the Linux terminal: `sudo apt update && sudo apt install -y python3-venv git`
3. Copy the project into **Linux files**, `cd` into it and follow the quick start.
4. If `localhost` does not load, run `flask --app stridelog run --host=0.0.0.0`
   and open <http://penguin.linux.test:5000>. Leave ChromeOS port forwarding off
   until HTTPS is set up.

## Development

```bash
pytest
pytest --cov          # with a coverage report
ruff check .
ruff format --check .
```

## Using the dashboard on a phone

The dashboard is a web page, so it opens in any phone's browser at your server's
address. It is laid out for small screens, and it can be added to the home screen so
that it opens like an app, with its own icon and no browser bar. It needs the same
password as on a computer, and your server must use HTTPS.

- **Android (Chrome):** open the dashboard, tap the three dots, then **Install app**
  or **Add to Home screen**.
- **iPhone (Safari):** open the dashboard, tap the Share button, then **Add to Home
  Screen**.

This is a shortcut to the web page, not a separate app. It needs a connection and does
not work offline.

## Password protection

The dashboard is open by default for local use. To require a password:

```bash
flask --app stridelog password set      # at least 10 characters
flask --app stridelog password remove
```

## Configuration

| Environment variable   | Default         | Purpose                            |
| ---------------------- | --------------- | ---------------------------------- |
| `STRIDELOG_TIMEZONE`   | `Europe/London` | Which calendar day a walk counts in |
| `STRIDELOG_SECRET_KEY` | random          | Keeps web sessions valid on restart |
| `STRIDELOG_PUBLIC_HOSTS` | none          | Host names of a public server       |

## Documentation

- [Architecture and accuracy](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Deploying with HTTPS](docs/DEPLOYMENT.md)
- [Android app plan](docs/ANDROID.md)
- [Roadmap](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)

## Disclaimer

Step and calorie figures are estimates and are not medical advice.

## Licence

[MIT](LICENSE)
