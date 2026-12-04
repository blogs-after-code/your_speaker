#!/usr/bin/env python3
"""Your Speaker: serve the web page and mute/unmute the default audio output.

Works on Linux (pactl), macOS (osascript) and Windows (pycaw).
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


HOST = "127.0.0.1"
PORT = 8765
ORIGIN = f"http://{HOST}:{PORT}"
ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/svg/default-speaker.svg": ("svg/default-speaker.svg", "image/svg+xml"),
    "/svg/default-bin.svg": ("svg/default-bin.svg", "image/svg+xml"),
    "/svg/favicon.svg": ("svg/favicon.svg", "image/svg+xml"),
    "/fonts/PlusJakartaSans-Variable.woff2": ("fonts/PlusJakartaSans-Variable.woff2", "font/woff2"),
}


class AudioError(Exception):
    """Raised when the system audio cannot be read or changed."""


# ---------- Linux (PulseAudio / PipeWire) ----------

def pactl(*args):
    return subprocess.run(
        ["pactl", *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        timeout=2,
        env={**os.environ, "LC_ALL": "C"},
    ).stdout.strip()


def linux_get_muted():
    status = pactl("get-sink-mute", "@DEFAULT_SINK@")
    if status not in {"Mute: yes", "Mute: no"}:
        raise AudioError("Unexpected mute status")
    return status == "Mute: yes"


def linux_set_muted(muted):
    pactl("set-sink-mute", "@DEFAULT_SINK@", "1" if muted else "0")


# ---------- macOS (AppleScript, built in) ----------

def osascript(script):
    return subprocess.run(
        ["osascript", "-e", script],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        timeout=3,
    ).stdout.strip()


def mac_get_muted():
    status = osascript("output muted of (get volume settings)")
    if status not in {"true", "false"}:
        # Some outputs (e.g. certain HDMI/USB devices) have no mute switch.
        raise AudioError("This audio output does not support mute.")
    return status == "true"


def mac_set_muted(muted):
    osascript(f"set volume output muted {'true' if muted else 'false'}")


# ---------- Windows (pycaw, installed with pip) ----------

def windows_volume():
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    speakers = AudioUtilities.GetSpeakers()
    if hasattr(speakers, "EndpointVolume"):  # newer pycaw
        return speakers.EndpointVolume
    interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)  # older pycaw
    return cast(interface, POINTER(IAudioEndpointVolume))


def windows_call(action):
    # Each web request runs in its own thread, and Windows COM needs
    # to be switched on for every thread that uses it.
    import comtypes

    comtypes.CoInitialize()
    try:
        return action(windows_volume())
    finally:
        comtypes.CoUninitialize()


def windows_get_muted():
    return bool(windows_call(lambda volume: volume.GetMute()))


def windows_set_muted(muted):
    windows_call(lambda volume: volume.SetMute(1 if muted else 0, None))


# ---------- Pick the right backend for this computer ----------

if sys.platform == "darwin":
    _get, _set = mac_get_muted, mac_set_muted
elif sys.platform == "win32":
    _get, _set = windows_get_muted, windows_set_muted
else:
    _get, _set = linux_get_muted, linux_set_muted


def get_muted():
    try:
        return _get()
    except AudioError:
        raise
    except Exception as failure:  # missing tool, timeout, COM error...
        raise AudioError(str(failure)) from failure


def set_muted(muted):
    try:
        _set(muted)
    except AudioError:
        raise
    except Exception as failure:
        raise AudioError(str(failure)) from failure


def audio_state():
    return {"muted": get_muted()}


def check_requirements():
    """Stop early with a friendly message if something is missing."""
    if sys.platform == "darwin":
        if shutil.which("osascript") is None:
            raise SystemExit("osascript was not found. It ships with macOS.")
    elif sys.platform == "win32":
        try:
            import comtypes  # noqa: F401
            import pycaw.pycaw  # noqa: F401
        except ImportError:
            raise SystemExit("pycaw is missing. Run: py -m pip install pycaw")
    elif shutil.which("pactl") is None:
        raise SystemExit("pactl is missing. On Ubuntu: sudo apt install pulseaudio-utils")


class DeskHandler(BaseHTTPRequestHandler):
    timeout = 5

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, data):
        self.send_bytes(status, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}":
            self.send_json(403, {"error": f"Open {ORIGIN} directly."})
            return
        path = urlsplit(self.path).path
        if path == "/api/audio":
            try:
                self.send_json(200, audio_state())
            except AudioError:
                self.send_json(503, {"error": "Could not read the default audio output."})
        elif path in STATIC:
            filename, content_type = STATIC[path]
            self.send_bytes(200, (ROOT / filename).read_bytes(), content_type)
        else:
            self.send_json(404, {"error": "Page not found."})

    def do_POST(self):
        if self.headers.get("Host") != f"{HOST}:{PORT}" or self.headers.get("Origin") != ORIGIN:
            self.send_json(403, {"error": "Open the local desk to control audio."})
            return
        if self.path != "/api/audio":
            self.send_json(404, {"error": "Page not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 100:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict) or type(body.get("muted")) is not bool:
                raise ValueError
        except ValueError:
            self.send_json(400, {"error": "Expected a muted boolean."})
            return

        try:
            set_muted(body["muted"])
        except AudioError:
            self.send_json(503, {"error": "Could not change mute on the default audio output."})
            return
        self.send_json(200, {"muted": body["muted"]})

    def log_request(self, code="-", size="-"):
        # The desk checks audio continuously; keep successful reads quiet.
        if not (self.command == "GET" and self.path == "/api/audio" and code == 200):
            super().log_request(code, size)


if __name__ == "__main__":
    check_requirements()
    try:
        with ThreadingHTTPServer((HOST, PORT), DeskHandler) as server:
            print(f"Your Speaker is running at {ORIGIN} (Ctrl+C to stop).", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
