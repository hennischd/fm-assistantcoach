"""The local page: shows the career in the browser, computed here without any AI. Questions go to the Claude app."""

import json
import os
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any

from . import coaching, condition, game, history, matches, patches, planning, profile, staff, tactics, training, workload
from .bridge import Bridge, BridgeError

PORT = 5128
_PAGE = resources.files(__package__) / "page"
_FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/stadium.webp": ("stadium.webp", "image/webp"),
    **{f"/{name}": (name, "font/woff2") for name in (
        "text-latin.woff2", "text-latin-ext.woff2", "display-latin.woff2", "display-latin-ext.woff2")},
    # One file per language, so a translation needs no change here.
    **{f"/lang/{file.name}": (f"lang/{file.name}", "application/json") for file in (_PAGE / "lang").iterdir() if file.name.endswith(".json")},
}


def _rivals(bridge: Bridge) -> dict[str, Any]:
    """The coaches one could sign from the other clubs in the division, with the stars we'd expect in each area."""
    found = [person | {"stars": coaching.expected_stars(person["attributes"])}
             for person in staff.division_staff(bridge)["staff"] if person["job_type"] != staff.MANAGER]
    return {"staff": [person for person in found if person["stars"]], "needed": coaching.needed_attributes()}


def _record(bridge: Bridge) -> dict[str, Any]:
    history.record(bridge)
    return {"recorded": True}


_READS: dict[str, Callable[[Bridge], dict[str, Any]]] = {
    "/api/status": game.status,
    "/api/squad": game.squad,
    "/api/condition": condition.squad_condition,
    "/api/tactic": tactics.managed_tactic,
    "/api/matches": matches.matches,
    "/api/training": training.managed_training,
    "/api/planning": planning.planning,
    "/api/staff": staff.club_staff,
    "/api/key-attributes": staff.key_attributes,
    "/api/rivals": _rivals,
    "/api/profiles": profile.search_profiles,
    "/api/training-stars": coaching.training_stars,
    "/api/best-assignment": coaching.best_assignment,
    "/api/workload": workload.workload_check,
    "/api/patches": patches.patch_check,
    "/api/record": _record,
}
_PLAYER_READS: dict[str, Callable[[Bridge, int], dict[str, Any]]] = {
    "/api/player": lambda bridge, player_id: condition.player_development(bridge, player_id),
    "/api/changes": lambda bridge, player_id: history.player_changes(bridge, player_id),
}


class PageServer(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option would let a second server share the port instead of failing.
    allow_reuse_address = os.name != "nt"

    def __init__(self, bridge: Bridge, port: int = PORT):
        super().__init__(("127.0.0.1", port), _Handler)
        self.bridge = bridge
        # The game answers on its main thread: ask one thing at a time.
        self.game_lock = threading.Lock()


class _Handler(BaseHTTPRequestHandler):
    server: PageServer

    def do_GET(self) -> None:
        # Another website could point its own name at this machine to read the career; its Host header gives it away.
        if self.headers.get("Host") not in {f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")}:
            return self._send(403, "text/plain", b"Forbidden")
        url = urllib.parse.urlsplit(self.path)
        if url.path in _FILES:
            name, kind = _FILES[url.path]
            return self._send(200, kind, (_PAGE / name).read_bytes())
        if url.path in _PLAYER_READS:
            player_id = urllib.parse.parse_qs(url.query).get("id", [""])[0]
            if not player_id.isdecimal():
                return self._json(400, {"error": "id is missing"})
            return self._read(lambda bridge: _PLAYER_READS[url.path](bridge, int(player_id)))
        if url.path == "/api/new-coach":
            return self._new_coach(urllib.parse.parse_qs(url.query))
        if url.path in _READS:
            return self._read(_READS[url.path])
        return self._json(404, {"error": "Not found"})

    def _new_coach(self, query: dict[str, list[str]]) -> None:
        """Attributes as numbers by name, the areas to coach and optionally who leaves for the new coach."""
        leaving = query.get("leaving", [None])[0]
        areas = query.get("area")
        attributes = {name: query[name][0] for name in staff.ATTRIBUTES if name in query}
        numbers = [*attributes.values(), *([leaving] if leaving else [])]
        if not all(number.isdecimal() for number in numbers) or not set(areas or ()) <= coaching.AREAS.keys():
            return self._json(400, {"error": "Attributes have to be numbers and areas have to exist"})
        return self._read(lambda bridge: coaching.with_new_coach(
            bridge, {name: int(value) for name, value in attributes.items()}, areas, int(leaving) if leaving else None))

    def _read(self, read: Callable[[Bridge], dict[str, Any]]) -> None:
        try:
            with self.server.game_lock:
                result = read(self.server.bridge)
        except BridgeError as error:
            return self._json(503, {"error": str(error)})
        except Exception as error:  # an answer of an unexpected shape, e.g. after a game update
            self.log_error("%r", error)
            return self._json(500, {"error": f"Unexpected answer from the game: {error!r}"})
        return self._json(200, result)

    def _json(self, status: int, body: dict[str, Any]) -> None:
        self._send(status, "application/json", json.dumps(body, ensure_ascii=False).encode())

    def _send(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8" if kind.startswith(("text/", "application/")) else kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; font-src 'self'; "
            "form-action 'none'; "
            "frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        pass


def _already_running(address: str) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(address, timeout=3) as answer:
            return b"<title>Co-Trainer</title>" in answer.read()
    except OSError:
        return False


def main() -> None:
    address = f"http://localhost:{PORT}/"
    try:
        server = PageServer(Bridge())
    except OSError as error:
        if not _already_running(address):
            sys.exit(f"Port {PORT} ist belegt: {error}")
        webbrowser.open(address)
        return
    print(f"Der Co-Trainer läuft auf {address}. Zum Beenden Strg+C drücken oder dieses Fenster schließen.")
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
