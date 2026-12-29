"""The dashboard can be installed on a phone's home screen."""

import json
import struct
from pathlib import Path

import pytest

from stridelog import auth

STATIC = Path(__file__).resolve().parent.parent / "stridelog" / "static"


@pytest.fixture
def protected(app, anonymous):
    with app.app_context():
        auth.set_password("correct horse battery")
    return anonymous


def fetch(browser, path):
    """Return (status, body) and close the response, which streams a static file."""
    with browser.get(path) as response:
        return response.status_code, response.get_data()


def png_size(path):
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", header[16:24])


def test_manifest_is_public_and_describes_the_app(protected):
    # A browser fetches the manifest without logging in, so it must not need a password.
    status, body = fetch(protected, "/static/manifest.webmanifest")
    assert status == 200
    manifest = json.loads(body)
    assert manifest["name"] == "StrideLog"
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    assert manifest["theme_color"].startswith("#")


def test_every_manifest_icon_exists_at_its_stated_size(protected):
    manifest = json.loads(fetch(protected, "/static/manifest.webmanifest")[1])
    sizes = {icon["sizes"] for icon in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes
    assert any(icon.get("purpose") == "maskable" for icon in manifest["icons"])
    for icon in manifest["icons"]:
        assert icon["src"].startswith("/static/")
        assert fetch(protected, icon["src"])[0] == 200
        width, height = png_size(STATIC.parent / icon["src"].lstrip("/"))
        assert f"{width}x{height}" == icon["sizes"]


def test_pages_link_the_manifest_and_icons(protected):
    page = protected.get("/login", follow_redirects=True).get_data(as_text=True)
    assert 'rel="manifest"' in page
    assert 'name="theme-color"' in page
    assert 'rel="apple-touch-icon"' in page
    assert 'name="viewport"' in page


def test_apple_touch_icon_is_180_pixels():
    assert png_size(STATIC / "icons" / "apple-touch-icon.png") == (180, 180)
