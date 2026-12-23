"""The search profiles on a made-up squad; the game isn't involved."""

import json

import pytest

from cotrainer import lineup, profile, tactics

SLOT = {"id": 1, "name": "A", "position_in_possession": "AML", "role_in_possession": "Winger",
        "position_out_of_possession": "ML", "role_out_of_possession": "WideMidfielder"}
OTHER = SLOT | {"name": "B", "role_in_possession": "InsideForward"}
ROLES = {"in_possession": {"Winger": {"key": [1, 2], "useful": [3]}},
         "out_of_possession": {"WideMidfielder": {"key": [3, 1], "useful": [4]}}}

# The game's numbers for attributes; the names follow its language.
NAMES = {1: "Tempo", 2: "Dribbling", 3: "Ausdauer", 4: "Mut"}


@pytest.fixture
def profiles(monkeypatch, tmp_path):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    (tmp_path / profile.ROLES_FILE).write_text(json.dumps(ROLES), encoding="utf-8")

    def star(player, with_ball, without_ball):
        return {"id": player, "stars_in_possession": with_ball, "stars_out_of_possession": without_ball}

    players = [star(1, [4, 4], [3, 3]), star(2, [3, 3], [3, 3]), star(3, [2, 2], [2, 2]), star(4, [1, 1], [1, 1]), star(5, [5, 5], None)]
    monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": [SLOT, OTHER]})
    monkeypatch.setattr(lineup, "suitability", lambda bridge: {"slots": [{"players": players}] * 2})
    monkeypatch.setattr(profile, "squad_attributes", lambda bridge: {
        number: {"name": f"P{number}", "names": NAMES, "values": {1: tempo, 2: 12, 3: 11, 4: mut}}
        for number, tempo, mut in [(1, 16, 9), (2, 14, "8-12"), (3, 13, 10), (4, 1, 1), (5, 20, 20)]})
    return profile.search_profiles(None)


def test_floors_follow_the_own_best_players(profiles):
    found, = profiles["profiles"]
    # Player 5 is left out: no rating without the ball.
    assert found["based_on"] == ["P1", "P2", "P3"]
    assert [(item["name"], item["floor"], item["importance"]) for item in found["attributes"]] == [
        ("Ausdauer", 11, "key"), ("Tempo", 14, "key"), ("Dribbling", 12, "key"), ("Mut", 7, "useful")]
    assert found["match_at_least"] == 3


@pytest.mark.parametrize("name", ["Abschluss", "Finishing"])
def test_attributes_are_told_apart_by_number_in_every_language(monkeypatch, name):
    raw = {"UniqueId": 1, "Name": "A", "AttributesTechnical": [
        {"AttributeTypeInfo": {"ID": 13, "Name": name}, "AttributeValues": {"AttributeMinValue": 14, "AttributeMaxValue": 14}}]}
    monkeypatch.setattr(profile, "squad_rows", lambda *args: ([(None, raw)], []))
    assert profile.squad_attributes(None) == {1: {"name": "A", "names": {13: name}, "values": {13: 14}}}


def test_says_which_roles_are_missing(profiles):
    assert profiles["missing_roles"] == {"in_possession": ["InsideForward"]}


def test_every_role_of_the_game_comes_with_its_attributes(monkeypatch, tmp_path):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    marks = profile.role_marks()
    assert {phase: len(roles) for phase, roles in marks.items()} == {"in_possession": 40, "out_of_possession": 39}
    assert all(role["key"] for roles in marks.values() for role in roles.values())
    assert set(profile._PLAIN.values()) <= marks["in_possession"].keys()


def test_without_any_roles_the_squad_isnt_read(monkeypatch, tmp_path):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    (tmp_path / profile.ROLES_FILE).write_text("{}", encoding="utf-8")
    monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": [SLOT]})
    result = profile.search_profiles(None)
    assert result["profiles"] == []
    assert result["missing_roles"] == {"in_possession": ["Winger"], "out_of_possession": ["WideMidfielder"]}


def test_important_attributes_follow_the_place_in_the_tactic_or_the_trained_position(monkeypatch, tmp_path):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    (tmp_path / profile.ROLES_FILE).write_text(json.dumps(ROLES), encoding="utf-8")
    monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": [SLOT]})
    assert profile.important(None, 1) == {"position": "AML", "in_lineup": True, "key": [1, 2, 3], "useful": [4]}
    # Someone without a place: a winger by the position he trains, whose plain role is unknown without the ball.
    monkeypatch.setattr(profile, "squad_player", lambda bridge, player, paths: {"values": {profile._TRAINED: 1 << 11}})
    assert profile.important(None, 9) == {"position": "AMR", "in_lineup": False, "key": [1, 2], "useful": [3]}
