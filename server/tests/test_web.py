"""The local page's server, with the reads replaced: what they return is covered in test_server.py."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from cotrainer import condition, web
from cotrainer.bridge import Bridge, BridgeError


@pytest.fixture
def page():
    server = web.PageServer(Bridge("http://localhost:1"), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", headers=headers)
        try:
            with opener.open(request, timeout=5) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    yield get
    server.shutdown()
    server.server_close()


def test_serves_the_page(page):
    status, body = page("/")
    assert status == 200
    assert "<title>Co-Trainer</title>" in body  # how a second start recognises the first
    assert page("/app.js")[0] == page("/style.css")[0] == 200


def test_passes_on_what_was_read(page, monkeypatch):
    monkeypatch.setitem(web._READS, "/api/squad", lambda bridge: {"players": [{"name": "Jörg Ä"}]})
    status, body = page("/api/squad")
    assert (status, json.loads(body)["players"][0]["name"]) == (200, "Jörg Ä")


def test_says_when_the_game_is_not_running(page):
    status, body = page("/api/status")
    assert status == 503
    assert "Is Football Manager 27 running" in json.loads(body)["error"]


def test_survives_an_unexpected_answer(page, monkeypatch):
    monkeypatch.setitem(web._READS, "/api/tactic", lambda bridge: {}["items"])
    assert page("/api/tactic")[0] == 500


def test_player_needs_a_number(page, monkeypatch):
    def development(bridge, player_id):
        raise BridgeError(f"No player {player_id}")

    monkeypatch.setattr(condition, "player_development", development)
    assert page("/api/player")[0] == page("/api/player?id=x")[0] == 400
    assert "No player 7" in page("/api/player?id=7")[1]


def test_refuses_other_names_and_paths(page):
    assert page("/api/status", Host="evil.example")[0] == 403
    assert page("/../web.py")[0] == 404
