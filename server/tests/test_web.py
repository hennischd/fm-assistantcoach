"""The local page's server, with the reads replaced: what they return is covered in test_server.py."""

import json
import re
import threading
import urllib.error
import urllib.request
from importlib import resources

import pytest

from cotrainer import TESTED_GAME, __version__, condition, history, outlook, recap, rotation, talents, today, web, workload
from cotrainer.bridge import Bridge, BridgeError, MatchOn


@pytest.fixture
def page():
    server = web.PageServer(Bridge("http://localhost:1"), port=0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", headers=headers)
        try:
            with opener.open(request, timeout=5) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    get.address = f"http://127.0.0.1:{server.server_port}"
    yield get
    server.shutdown()
    server.server_close()


def test_serves_the_page(page):
    status, body = page("/")
    assert status == 200
    assert "<title>Co-Trainer</title>" in body  # how a second start recognises the first
    assert page("/app.js")[0] == page("/style.css")[0] == 200


def test_tells_its_version_without_the_game(page):
    assert json.loads(page("/api/version")[1]) == {"version": __version__, "tested_game": TESTED_GAME}


def test_serves_every_file_the_page_names():
    folder = resources.files("cotrainer") / "page"
    named = set(re.findall(r"url\((/[^)]+)\)", (folder / "style.css").read_text(encoding="utf-8")))
    assert named and named <= web._FILES.keys()
    assert all((folder / name).is_file() for name, _ in web._FILES.values())


def _texts(language):
    def flat(part, path=""):
        if isinstance(part, str):
            return {path: part}
        if isinstance(part, list):
            part = dict(enumerate(part))
        return {key: text for name, inner in part.items() for key, text in flat(inner, f"{path}.{name}".strip(".")).items()}

    folder = resources.files("cotrainer") / "page"
    return flat(json.loads((folder / f"lang/{language}.json").read_text(encoding="utf-8")))


LANGUAGES = sorted(path.removeprefix("/lang/").removesuffix(".json") for path in web._FILES if path.startswith("/lang/"))


def test_offers_every_language_it_has(page):
    offered = re.findall(r'name="language" value="(\w+)"', page("/")[1])
    assert sorted(offered) == LANGUAGES
    assert {"de", "en"} <= set(LANGUAGES)
    assert json.loads(page("/lang/de.json")[1])["nav"]["squad"] == "Mannschaft"


@pytest.mark.parametrize("language", LANGUAGES)
def test_languages_say_the_same(language):
    german, other = _texts("de"), _texts(language)
    assert other.keys() == german.keys()
    assert all(other.values())
    for key, text in german.items():
        assert set(re.findall(r"{\w+}", other[key])) == set(re.findall(r"{\w+}", text)), key


def test_every_text_the_page_uses_exists():
    folder = resources.files("cotrainer") / "page"
    # Plurals are named without their form.
    known = {re.sub(r"\.(one|other)$", "", key) for key in _texts("de")}
    script, markup = ("".join((folder / name).read_text(encoding="utf-8") for name in names) for names in (("app.js", "roles.js", "recap.js"), ("index.html",)))
    used = set(re.findall(r'data-t(?:-label)?="([^"]+)"', markup)) | set(re.findall(r'"([a-z]+\.[a-z_0-9]+)"', script))
    assert len(used) > 100 and used <= known


def test_the_page_knows_every_code_of_the_checks():
    texts = _texts("de")
    for level in workload._LEVELS:
        assert f"levels.{level}" in texts and f"workload.advice.{level}" in texts
    for topic in today.TOPICS:
        assert f"today.advice.{topic}" in texts and f"today.open.{topic}" in texts and f"today.short.{topic}" in texts
    assert all(f"today.urgency.{urgency}" in texts for urgency in today.URGENCIES)
    assert all(f"outlook.{reason}" in texts or f"outlook.{reason}.other" in texts for reason in outlook.REASONS)
    assert all(f"outlook.steps.{step}" in texts for step in outlook.STEPS)
    assert all(f"rotation.plans.{plan}" in texts for plan in rotation.PLANS)
    for reason in ("international", "trial", "ineligible"):
        assert all(f"{place}{reason}" in texts for place in ("common.", "squad.", "today.", "matchup.out_"))
    assert all(f"recap.unreadable.{part}" in texts for part in recap.PARTS) and all(f"recap.nothing.{stat}" in texts for stat in recap.BEST)
    assert all(f"talents.steps.{step}" in texts for step in talents.STEPS) and all(f"talents.trend.{trend}" in texts for trend in talents.TRENDS)


def test_sends_pictures_and_fonts_as_they_are(page):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"{page.address}/stadium.webp", timeout=5) as answer:
        assert answer.headers["Content-Type"] == "image/webp"
        assert answer.read()[8:12] == b"WEBP"


def test_passes_on_what_was_read(page, monkeypatch):
    monkeypatch.setitem(web._READS, "/api/squad", lambda bridge: {"players": [{"name": "Jörg Ä"}]})
    status, body = page("/api/squad")
    assert (status, json.loads(body)["players"][0]["name"]) == (200, "Jörg Ä")


def test_says_when_the_game_is_not_running(page):
    status, body = page("/api/status")
    assert status == 503
    assert "Is Football Manager 27 running" in json.loads(body)["error"]


def test_tells_a_running_match_from_other_failures(page, monkeypatch):
    def refuse(bridge):
        raise MatchOn("A match is being played.")

    monkeypatch.setitem(web._READS, "/api/tactic", refuse)
    status, body = page("/api/tactic")
    assert (status, json.loads(body)) == (409, {"error": "A match is being played.", "match_on": True})


def test_survives_an_unexpected_answer(page, monkeypatch):
    monkeypatch.setitem(web._READS, "/api/tactic", lambda bridge: {}["items"])
    assert page("/api/tactic")[0] == 500


def test_player_needs_a_number(page, monkeypatch):
    def development(bridge, player_id):
        raise BridgeError(f"No player {player_id}")

    monkeypatch.setattr(condition, "player_development", development)
    assert page("/api/player")[0] == page("/api/player?id=x")[0] == 400
    assert "No player 7" in page("/api/player?id=7")[1]


def test_keeps_a_snapshot_and_shows_what_changed(page, monkeypatch):
    kept = []
    monkeypatch.setattr(history, "record", kept.append)
    monkeypatch.setattr(history, "player_changes", lambda bridge, player_id: {"since": "2026-08-22", "changes": [], "id": player_id})
    assert page("/api/changes")[0] == 400
    assert json.loads(page("/api/changes?id=7")[1])["id"] == 7
    assert not kept  # looking at a player must not write
    assert page("/api/record")[0] == 200
    assert len(kept) == 1


def test_refuses_other_names_and_paths(page):
    assert page("/api/status", Host="evil.example")[0] == 403
    assert page("/../web.py")[0] == 404


def test_hands_a_new_coach_to_the_estimate(page, monkeypatch):
    monkeypatch.setattr(web.coaching, "with_new_coach", lambda bridge, *given: {"given": given})
    status, body = page("/api/new-coach?attacking=15&tactical=12&area=fitness&leaving=7")
    assert (status, json.loads(body)["given"]) == (200, [{"attacking": 15, "tactical": 12}, ["fitness"], 7])
    assert page("/api/new-coach?attacking=x")[0] == page("/api/new-coach?area=nowhere")[0] == 400


def test_rates_the_coaches_one_could_sign(page, monkeypatch):
    values = dict.fromkeys(web.staff.ATTRIBUTES, 20)
    manager = {"job_type": web.staff.MANAGER, "attributes": values}
    monkeypatch.setattr(web.coaching, "people", lambda bridge: {"staff": [{"id": 1}]})
    monkeypatch.setattr(web.coaching, "search_staff", lambda bridge: {"staff": [
        {"id": 1, "job_type": 2, "free": False, "attributes": values},  # already works for the user
        {"id": 2, "job_type": 2, "free": True, "attributes": values},
        {"id": 3, "job_type": 2, "free": True, "attributes": dict.fromkeys(values)},  # a doctor: the game shows no attributes
        manager | {"id": 4, "free": False}, manager | {"id": 5, "free": True}]})
    monkeypatch.setattr(web.coaching, "division_staff", lambda bridge: {"staff": [
        {"id": 2, "job_type": 2, "free": True, "attributes": values}, {"id": 6, "job_type": 2, "free": False, "attributes": values}]})
    answer = json.loads(page("/api/market")[1])
    assert [coach["id"] for coach in answer["staff"]] == [2, 5, 6]
    assert answer["staff"][0]["stars"] == dict.fromkeys(web.coaching.AREAS, 5)
    assert answer["looked_at"] == {"staff_search": 5, "division": 2}
