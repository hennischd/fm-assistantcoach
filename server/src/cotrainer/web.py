"""The local page: shows the career in a window of its own or the browser, computed here without any AI. Questions go to the AI the user chose."""

import json
import os
import shutil
import sys
import threading
import urllib.parse
import urllib.request
import webbrowser
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any

from . import (
    TESTED_GAME, __version__, aftermatch, club, coaching, condition, game, history, league, live, matches, matchup, mentoring, opponent, outlook, patches,
    planning, player, profile, ratings, recap, rotation, sales, schedule, scouting, settings, staff, styles, tactics, talents, today, training, workload,
)
from .assistants import ASSISTANTS, ChatError
from .bridge import Bridge, BridgeError, MatchOn
from .chat import Chat
from .window import NoWindow, Window

PORT = 5128
# app.sh looks for this line, to tell a closed window from a failure.
GOODBYE = "Das Fenster ist zu, der Co-Trainer ist beendet."
_PAGE = resources.files(__package__) / "page"
_FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/roles.js": ("roles.js", "text/javascript"),
    "/recap.js": ("recap.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/stadium.webp": ("stadium.webp", "image/webp"),
    **{f"/{file.name}": (file.name, "font/woff2") for file in _PAGE.iterdir() if file.name.endswith(".woff2")},
    # One file per language, so a translation needs no change here.
    **{f"/lang/{file.name}": (f"lang/{file.name}", "application/json") for file in (_PAGE / "lang").iterdir() if file.name.endswith(".json")},
}


def _record(bridge: Bridge) -> dict[str, Any]:
    history.record(bridge)
    return {"recorded": True}


def _setup() -> dict[str, Any]:
    """How other programs on this computer start the co-trainer's tools, and which AIs the page finds here."""
    found = {}
    for ai, assistant in ASSISTANTS.items():
        try:
            found[ai] = bool(assistant.program())
        except ChatError:
            found[ai] = False
    # uv tells what it runs where it lies itself. Programs opened by a click often wouldn't find it by name.
    uv = os.environ.get("UV") or shutil.which("uv") or "uv"
    return {"found": found, "command": uv, "args": ["run", "--directory", str(Path(__file__).parents[2]), "fm-cotrainer"]}


_READS: dict[str, Callable[[Bridge], dict[str, Any]]] = {
    "/api/status": game.status,
    "/api/squad": game.squad,
    "/api/condition": condition.squad_condition,
    "/api/tactic": tactics.managed_tactic,
    "/api/instructions": tactics.player_instructions,
    "/api/opponent": opponent.report,
    "/api/matchup": matchup.suggest,
    "/api/matches": matches.matches,
    "/api/live": live.current,
    "/api/review": matches.review,
    "/api/training": training.managed_training,
    "/api/training-plan": schedule.training_plan,
    "/api/styles": styles.style_check,
    "/api/planning": planning.planning,
    "/api/outlook": outlook.outlook,
    "/api/talents": talents.talents,
    "/api/rotation": rotation.rotation,
    "/api/sales": sales.sales,
    "/api/staff": staff.club_staff,
    "/api/key-attributes": staff.key_attributes,
    "/api/market": coaching.market,
    "/api/profiles": profile.search_profiles,
    "/api/training-stars": coaching.training_stars,
    "/api/best-assignment": coaching.best_assignment,
    "/api/today": today.today,
    "/api/workload": workload.workload_check,
    "/api/patches": patches.patch_check,
    "/api/contracts": player.contracts,
    "/api/out-on-loan": player.out_on_loan,
    "/api/penalty-takers": tactics.penalty_takers,
    "/api/upcoming": league.upcoming,
    "/api/messages": league.unread_messages,
    "/api/inbox": lambda bridge: league.inbox(bridge, with_text=True),
    "/api/table": league.table,
    "/api/leaders": league.leaders,
    "/api/recap": recap.recap,
    "/api/finances": club.finances,
    "/api/transfer-clauses": club.transfer_clauses,
    "/api/board": club.board,
    "/api/facilities": club.facilities,
    "/api/record": _record,
    "/api/mentoring": mentoring.groups,
    "/api/scouting": scouting.found,
    "/api/recruitment-focuses": scouting.focuses,
    "/api/recommendations": scouting.recommendations,
    "/api/ratings": ratings.rate_squad,
    "/api/ratings-youth": ratings.rate_youth,
    "/api/rated-scouted": ratings.rate_scouted,
    "/api/rated-league": ratings.rate_league,
}
_PLAYER_READS: dict[str, Callable[[Bridge, int], dict[str, Any]]] = {
    "/api/player": lambda bridge, player_id: condition.player_development(bridge, player_id),
    "/api/changes": lambda bridge, player_id: history.player_changes(bridge, player_id),
    "/api/important": lambda bridge, player_id: profile.important(bridge, player_id),
    "/api/career": lambda bridge, player_id: player.record(bridge, player_id),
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
        self.chat = Chat()
        self.window: Window | None = None

    def show(self) -> None:
        """Brings the page to the front, wherever it is."""
        if self.window:
            self.window.show()
        else:
            webbrowser.open(_address(self.server_port))


class _Handler(BaseHTTPRequestHandler):
    server: PageServer

    def do_GET(self) -> None:
        # Another website could point its own name at this machine to read the career; its Host header gives it away.
        if not self._own_host():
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
        if url.path == "/api/rival":
            team = urllib.parse.parse_qs(url.query).get("team", [""])[0]
            return self._read(lambda bridge: league.rival_squad(bridge, team))
        if url.path == "/api/analysis":
            index = urllib.parse.parse_qs(url.query).get("match", [""])[0]
            return self._read(lambda bridge: aftermatch.analyse(bridge, int(index) if index.isdecimal() else None))
        if url.path == "/api/new-coach":
            return self._new_coach(urllib.parse.parse_qs(url.query))
        if url.path == "/api/chat":
            ai = urllib.parse.parse_qs(url.query).get("ai", ["claude"])[0]
            if ai not in ASSISTANTS:
                return self._json(400, {"error": "Unknown AI"})
            return self._json(200, {"messages": self.server.chat.messages(ai)})
        if url.path == "/api/version":  # known without the game
            return self._json(200, {"version": __version__, "tested_game": TESTED_GAME})
        if url.path == "/api/setup":
            return self._json(200, _setup())
        if url.path == "/api/settings":
            return self._json(200, settings.load() | {"window": self.server.window is not None})
        if url.path in _READS:
            return self._read(_READS[url.path])
        return self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        # A question costs the user some of their plan and a search replaces their filter, so only the page itself may ask.
        if not self._own_host() or self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            return self._send(403, "text/plain", b"Forbidden")
        try:
            size = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(size)) if 0 < size <= 20_000 else {}
        except ValueError:
            body = {}
        if self.path == "/api/show":
            self.server.show()
            return self._json(200, {})
        if self.path == "/api/settings":
            return self._set(body)
        if self.path == "/api/search-players":
            position = body.get("position") if isinstance(body, dict) else None
            if position not in ratings.POSITIONS:
                return self._json(400, {"error": "position is missing"})
            return self._read(lambda bridge: ratings.rate_search(bridge, position))
        ai = body.get("ai", "claude") if isinstance(body, dict) else None
        if not isinstance(ai, str) or ai not in ASSISTANTS:
            return self._json(400, {"error": "Unknown AI"})
        try:
            if self.path == "/api/chat":
                question = body.get("question")
                if not isinstance(question, str) or not question.strip():
                    return self._json(400, {"error": "question is missing"})
                return self._answer(ai, question.strip())
            if self.path == "/api/chat/new":
                self.server.chat.reset(ai)
            elif self.path == "/api/chat/sign-in":
                ASSISTANTS[ai].sign_in()
            else:
                return self._json(404, {"error": "Not found"})
        except ChatError as error:
            return self._json(503, {"error": str(error), "code": error.code})
        return self._json(200, {})

    def _own_host(self) -> bool:
        return self.headers.get("Host") in {f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")}

    def _set(self, chosen: Any) -> None:
        if not isinstance(chosen, dict) or not chosen or not all(
                isinstance(value, str) and value in settings.CHOICES.get(name, ()) for name, value in chosen.items()):
            return self._json(400, {"error": "Unknown setting"})
        try:
            for name, value in chosen.items():
                settings.save(name, value)
        except OSError as error:
            return self._json(500, {"error": str(error)})
        return self._json(200, settings.load())

    def _answer(self, ai: str, question: str) -> None:
        """One JSON object per line, as the answer grows."""
        self._head(200, "application/x-ndjson")
        listening = True

        def tell(event: dict[str, str]) -> None:
            nonlocal listening
            try:
                if listening:
                    self.wfile.write(json.dumps(event, ensure_ascii=False).encode() + b"\n")
            except OSError:
                listening = False  # the page was closed; the answer is kept for its next visit

        try:
            for event in self.server.chat.ask(ai, question):
                tell(event)
            tell({"done": "yes"})
        except ChatError as error:
            tell({"error": str(error), "code": error.code})
        except Exception as error:
            self.log_error("%r", error)
            tell({"error": repr(error), "code": "failed"})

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
        except MatchOn as error:
            return self._json(409, {"error": str(error), "match_on": True})
        except BridgeError as error:
            return self._json(503, {"error": str(error)})
        except Exception as error:  # an answer of an unexpected shape, e.g. after a game update
            self.log_error("%r", error)
            return self._json(500, {"error": f"Unexpected answer from the game: {error!r}"})
        return self._json(200, result)

    def _json(self, status: int, body: dict[str, Any]) -> None:
        self._send(status, "application/json", json.dumps(body, ensure_ascii=False).encode())

    def _send(self, status: int, kind: str, body: bytes) -> None:
        self._head(status, kind, len(body))
        self.wfile.write(body)

    def _head(self, status: int, kind: str, size: int | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8" if kind.startswith(("text/", "application/")) else kind)
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; font-src 'self'; "
            "form-action 'none'; "
            "frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        pass


def _address(port: int = PORT) -> str:
    return f"http://localhost:{port}/"


def _already_running(address: str) -> bool:
    try:
        with _opener().open(address, timeout=3) as answer:
            return b"<title>Co-Trainer</title>" in answer.read()
    except OSError:
        return False


def _show_running(address: str) -> None:
    request = urllib.request.Request(f"{address}api/show", data=b"", headers={"Origin": address.rstrip("/")})
    try:
        _opener().open(request, timeout=5).close()
    except OSError:  # an older version, which only knows the browser
        webbrowser.open(address)


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def main() -> None:
    address = _address()
    try:
        server = PageServer(Bridge())
    except OSError as error:
        if not _already_running(address):
            sys.exit(f"Port {PORT} ist belegt: {error}")
        return _show_running(address)
    if settings.load()["open_in"] == "window":
        try:
            _in_window(server, address)
        except NoWindow as reason:
            print(f"Ein eigenes Fenster geht hier nicht ({reason}). Die Seite kommt deshalb in den Browser.")
    print(f"Der Co-Trainer läuft auf {address}. Zum Beenden Strg+C drücken oder dieses Fenster schließen.", flush=True)
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _in_window(server: PageServer, address: str) -> None:
    """Ends the whole program with the window. Returns only by NoWindow."""

    ended = threading.Event()

    def end() -> None:
        # Quitting from the menu bar ends the program right after this, without coming back to Python.
        if not ended.is_set():
            ended.set()
            server.chat.stop()
            print(GOODBYE, flush=True)

    server.window = Window(address, end)
    print(f"Der Co-Trainer läuft in einem eigenen Fenster. Schließt du es, ist er beendet. Adresse: {address}", flush=True)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    try:
        server.window.run()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        print(f"Das Fenster ist ausgefallen ({error!r}). Die Seite kommt deshalb in den Browser.", flush=True)
        server.window = None
        webbrowser.open(address)
        serving.join()
    end()
    # Not by returning: threads still waiting for the closed window would keep the program alive.
    os._exit(0)


if __name__ == "__main__":
    main()
