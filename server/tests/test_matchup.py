"""The eleven against the next opponent on made-up players; the game isn't involved."""

import json
from importlib import resources

import pytest

from cotrainer import game, matches, matchup, opponent, planning, ratings, tactics

NAMES = {14: "Kopfballtechnik", 21: "Tackling", 22: "Technik", 39: "Antritt", 42: "Schnelligkeit", 45: "Sprunghöhe", 10: "Eins gegen Eins"}
PHASES = ("in_possession", "out_of_possession")


def player(player_id, index, spots=("AML",), **attributes):
    return {"id": player_id, "name": f"P{player_id}", "attributes": {number: 12 for number in range(47)} | {int(key[1:]): value for key, value in attributes.items()},
            "roles": [{"phase": phase, "position": spot, "role": "R", "index": index} for spot in spots for phase in PHASES]}


@pytest.fixture
def suggest(monkeypatch):
    def run(players, holders=((1, "AML"),), states=None, date="2026-08-29", upcoming=(), **report):
        slots = [{"id": holder, "name": f"P{holder}", **{f"position_{phase}": spot for phase in PHASES}, **{f"role_{phase}": "R" for phase in PHASES}}
                 for holder, spot in holders]
        monkeypatch.setattr(opponent, "report", lambda bridge: {
            "opponent": "H", "date": date, "venue": "home", "strengths": [], "weaknesses": [], "expected_style": None, "expected_formation": None,
            "formations": {"faced": {"in_possession": []}}} | report)
        monkeypatch.setattr(ratings, "recent", lambda bridge: {"players": players, "attribute_names": NAMES, "roles_without_attributes": []})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {
            "name": "4-3-3 DM Breit (Kontrolliert)", "formation_in_possession": "4-1-2-3 DM Breit", "formation_out_of_possession": "4-1-4-1 DM", "lineup": slots})
        fit = {"available": True, "injured": False, "loaned_out": False, "condition": 100, "sharpness": 100}
        monkeypatch.setattr(planning, "squad_state", lambda bridge: {one["id"]: fit | (states or {}).get(one["id"], {}) for one in players})
        monkeypatch.setattr(matches, "matches", lambda bridge: {"upcoming": [{"date": day, "opponent": name} for day, name in upcoming]})
        monkeypatch.setattr(game, "status", lambda bridge: {"game_date": "2026-08-28"})
        return matchup.suggest(None)
    return run


SLOW = "Was die Schnelligkeit angeht, hat die Mannschaft noch Luft nach oben."


def test_the_report_decides_between_two_alike(suggest):
    players = [player(1, 62), player(2, 61, a42=17, a39=17)]
    assert suggest(players)["changes"] == 0
    found = suggest(players, weaknesses=[SLOW])
    [place] = found["lineup"]
    assert (place["name"], place["instead_of"]["name"], place["against"]) == ("P2", "P1", 6.2)
    assert place["reasons"] == [{"kind": "topic", "topic": "slow", "attributes": [
        {"attribute_id": 42, "name": "Schnelligkeit", "value": 17, "instead": 12}, {"attribute_id": 39, "name": "Antritt", "value": 17, "instead": 12}]}]
    assert found["topics"][0]["evidence"] == [{"kind": "weak", "text": SLOW}]
    assert found["average"] > found["average_now"]


def test_but_not_against_a_clearly_better_player(suggest):
    [place] = suggest([player(1, 75), player(2, 61, a42=20, a39=20)], weaknesses=[SLOW])["lineup"]
    assert place["id"] == 1 and not place["changed"] and place["instead_of"] is None and place["next_in_line"]["id"] == 2
    assert place["reasons"] == [{"kind": "index", "value": 75, "instead": 61, "than": "P2"}]


def test_the_holder_keeps_the_place_when_it_is_close(suggest):
    assert suggest([player(1, 60), player(2, 62)])["changes"] == 0
    assert suggest([player(1, 60), player(2, 63)])["changes"] == 1


def test_who_is_out_and_who_is_tired(suggest):
    players = [player(1, 70), player(2, 60)]
    found = suggest(players, states={1: {"available": False, "injured": True}})
    assert found["lineup"][0]["instead_of"]["out"] == "injured" and found["left_out"] == [{"id": 1, "name": "P1", "reason": "injured"}]
    assert suggest(players, states={1: {"condition": 70}})["lineup"][0]["reasons"] == [{"kind": "shape", "than": "P1"}]
    # A week later they have recovered, while missing match practice stays.
    assert suggest(players, states={1: {"condition": 70}}, date="2026-09-05")["changes"] == 0
    assert suggest(players, states={1: {"sharpness": 40}}, date="2026-09-05")["changes"] == 1


def test_a_player_moves_and_nobody_plays_twice(suggest):
    players = [player(1, 60, ("AML", "ST")), player(2, 50, ("ST",)), player(3, 65)]
    left, striker = suggest(players, holders=((1, "AML"), (2, "ST")))["lineup"]
    assert (left["id"], striker["id"], striker["moved_from"]) == (3, 1, "AML")
    # Every place filled comes before the highest sum, and an empty one is no crash.
    left, striker = suggest(players[:1], holders=((1, "AML"), (2, "ST")))["lineup"]
    assert [left["id"], striker["id"]].count(None) == 1


def test_a_holder_who_cannot_play_there(suggest):
    [place] = suggest([player(1, 70, ("ST",)), player(2, 50)])["lineup"]
    assert place["reasons"] == [{"kind": "position", "than": "P1"}] and place["instead_of"]["total"] is None


@pytest.mark.parametrize(("report", "topics"), [
    ({"strengths": ["Es gibt Spieler mit einer sehr guten Sprungkraft in der Mannschaft."]}, ["strong_in_the_air"]),
    # What helps against it stands in brackets, and a heading technique is no technique.
    ({"strengths": ["Gutes Niveau in Sachen Kopfballtechnik. (Aches Tackling kann helfen, dagegen anzugehen)"]}, ["strong_in_the_air"]),
    ({"weaknesses": ["Was Eins-gegen-eins-Situationen angeht, hat die Mannschaft nicht die besten Torhüter."]}, ["keeper_on_shots"]),
    ({"expected_style": "Flügelspiel"}, ["wide_play"]), ({"expected_style": "Wing Play"}, ["wide_play"]),
    ({"expected_formation": "5-3-2 DM FV"}, ["sits_deep", "two_strikers"]), ({"expected_formation": "4-3-3 DM Breit"}, []),
    ({"expected_formation": "5-2-2-1 DM OM"}, ["sits_deep"]), ({"strengths": ["Oliver Baumann ist eine sehr gute Option im Tor."]}, [])])
def test_reads_the_report(suggest, report, topics):
    assert [topic["topic"] for topic in suggest([player(1, 60)], **report)["topics"]] == topics


def test_formations_with_enough_behind_them(suggest):
    def faced(*items):
        return {"formations": {"faced": {"in_possession": [{"formation": name, "minutes": minutes, "chances": chances} for name, minutes, chances in items]}}}

    found = suggest([player(1, 60)], **faced(("4-3-3 DM Breit", 180, 4), ("4-4-2", 90, 5), ("5-3-2", 20, 9), ("4-2-4", 300, 1)))["formations_against_them"]
    assert found == {"own": {"formation": "4-3-3 DM Breit", "minutes": 180, "chances_per_90": 2.0},
                     "best": {"formation": "4-4-2", "minutes": 90, "chances_per_90": 5.0}}
    assert suggest([player(1, 60)], **faced(("4-2-4", 300, 1)))["formations_against_them"] is None


def test_every_language_words_every_topic():
    folder = resources.files("cotrainer") / "page/lang"
    for file in folder.iterdir():
        assert json.loads(file.read_text(encoding="utf-8"))["matchup"]["topics"].keys() == matchup.TOPICS.keys()
