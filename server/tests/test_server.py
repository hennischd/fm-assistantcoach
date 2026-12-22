"""Runs the tools against a stand-in for the bridge that answers in the plugin's JSON format. The game isn't involved."""

import asyncio
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from mcp import Client

from cotrainer import game
from cotrainer.bridge import Bridge, BridgeError
from cotrainer.server import create_server


@pytest.fixture
def fake():
    """answers: path -> function(query) -> (status, body)."""
    answers, requests = {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(url.query)
            requests.append((url.path, query))
            status, body = answers[url.path](query)
            data = (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Bridge(f"http://localhost:{server.server_port}", timeout=5), answers, requests
    server.shutdown()
    server.server_close()


def row(values, **extra):
    return {"source": {"$ref": "Person", "index": 1}, "values": values, **extra}


def squad_lists(answers, first_team, screen=()):
    lists = {"Team.Players": first_team, "Team.FilteredPlayers": screen}
    answers["/get"] = lambda q: (200, {"items": list(lists[q["list"][0]])})


def test_squad_maps_paths_to_fields(fake):
    bridge, answers, requests = fake
    squad_lists(answers, [row({"UniqueId": 7, "Name": "Jörg Ä", "IsInjured": False})])
    result = game.squad(bridge)
    assert result["count"] == 1
    assert result["players"][0]["id"] == 7
    assert result["players"][0]["name"] == "Jörg Ä"
    assert result["players"][0]["injured"] is False
    assert requests[0][1]["props"][0].split(",") == list(game.SQUAD_FIELDS.values())
    # Without these contexts the game leaves the ratings open.
    assert all(query["contexts"] == ["true"] for _, query in requests)


def test_squad_joins_both_lists(fake):
    bridge, answers, _ = fake
    squad_lists(answers, [row({"UniqueId": 1}), row({"UniqueId": 2})], [row({"UniqueId": 2}), row({"UniqueId": 3})])
    result = game.squad(bridge)
    assert (result["count"], result["first_team_count"]) == (3, 2)
    assert [(p["id"], p["first_team_squad"]) for p in result["players"]] == [(1, True), (2, True), (3, False)]


def test_squad_reports_what_the_game_left_open(fake):
    bridge, answers, _ = fake
    first = row({"UniqueId": 1}, pending=["AverageRating"])
    squad_lists(answers, [first, row({"UniqueId": 2}, pending=["AverageRating"], errors={"BestRole": "x"})], [first])
    assert game.squad(bridge)["unanswered"] == {"AverageRating": 2, "BestRole": 1}


@pytest.mark.parametrize(
    ("raw", "shown"), [(0, None), (6.570000171661377, 6.57), (7.199999809265137, 7.19), (6.900000095367432, 6.9), (None, None)])
def test_ratings_read_like_the_games_screen(fake, raw, shown):
    bridge, answers, _ = fake
    squad_lists(answers, [row({"UniqueId": 1, "AverageRating": raw, "Condition": -1})])
    player = game.squad(bridge)["players"][0]
    assert player["average_rating"] == shown
    assert player["condition"] is None


def test_status_with_career(fake):
    bridge, answers, _ = fake
    answers["/status"] = lambda q: (200, {"gameVersion": "27.2.1"})
    values = {"Human": {"Name": "H", "Club.Name": "SC", "Team.Name": "SC"}, "game": {"CurrentGameDate": "2026-08-01"}}
    answers["/get"] = lambda q: (200, row(values[q["root"][0]]))
    result = game.status(bridge)
    assert result["career_loaded"] is True
    assert (result["gameVersion"], result["club"], result["game_date"]) == ("27.2.1", "SC", "2026-08-01")


@pytest.mark.parametrize("answer", [(409, "The source record has no value yet."), (200, row({}, pending=["Club.Name"]))])
def test_status_on_the_start_screen(fake, answer):
    bridge, answers, _ = fake
    answers["/status"] = lambda q: (200, {"gameVersion": "27.2.1"})
    answers["/get"] = lambda q: answer
    assert game.status(bridge)["career_loaded"] is False


def test_errors_carry_the_games_reason(fake):
    bridge, answers, _ = fake
    answers["/get"] = lambda q: (400, "No properties requested")
    with pytest.raises(BridgeError, match="400: No properties requested"):
        bridge.get("/get")


def test_foreign_service_on_the_port(fake):
    bridge, answers, _ = fake
    answers["/status"] = lambda q: (200, "<html>")
    with pytest.raises(BridgeError, match="Something else"):
        bridge.get("/status")


def test_game_not_running():
    with pytest.raises(BridgeError, match="Is Football Manager 27 running"):
        Bridge("http://localhost:1").get("/status")


def test_tools_over_mcp(fake):
    bridge, answers, requests = fake
    answers["/get"] = lambda q: (200, {"count": 0, "items": []})

    async def run():
        async with Client(create_server(bridge)) as client:
            tools = {tool.name for tool in (await client.list_tools()).tools}
            result = await client.call_tool(
                "fm_get", {"props": ["Name", "Age"], "list_path": "Team.Players", "contexts": ["InPossession:true", "A:1"]})
            return tools, result

    tools, result = asyncio.run(run())
    assert tools == {"fm_status", "fm_get_managed_squad", "fm_get", "fm_find_properties"}
    assert not result.is_error
    query = requests[-1][1]
    assert query["props"] == ["Name,Age"]
    assert query["list"] == ["Team.Players"]
    assert query["ctx"] == ["InPossession:true", "A:1"]
    assert "base" not in query
