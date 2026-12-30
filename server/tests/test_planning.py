"""The rules behind the line-up suggestions, with the reads from the game replaced."""

import pytest

from cotrainer import condition, game, planning, tactics

CLUB = "Köln"


def person(player_id, **changes):
    return {"id": player_id, "name": f"P{player_id}", "age": 25, "condition": 100, "sharpness": 100, "average_rating": None,
            "morale": "Gut", "morale_value": 14, "injured": False, "on_loan": False, "contract_club": CLUB} | changes


@pytest.fixture
def career(monkeypatch):
    """squad, eleven as (player, position) and stars as one {player: stars} for each place."""
    def set_up(squad, eleven, stars, bans=()):
        monkeypatch.setattr(game, "status", lambda bridge: {"club": CLUB})
        monkeypatch.setattr(game, "squad", lambda bridge: {"players": squad})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {
            "lineup": [{"id": player, "position_in_possession": position} for player, position in eleven]})
        monkeypatch.setattr(condition, "squad_condition", lambda bridge: {"players": [
            {"id": player["id"], "injury": None, "bans": [{}] if player["id"] in bans else []} for player in squad]})
        monkeypatch.setattr(planning.lineup, "suitability", lambda bridge: {"slots": [
            {"players": [{"id": player, "stars_in_possession": [value, value], "stars_out_of_possession": None}
                         for player, value in place.items()]} for place in stars]})
    return set_up


def better(result):
    return [option["id"] for option in result["places"][0]["better"]]


def test_suggests_only_what_is_clearly_better(career):
    career([person(1), person(2), person(3)], [(1, "ST")], [{1: 3, 2: 3.4, 3: 4}])
    assert better(planning.planning(None)) == [3]


def test_shape_can_outweigh_stars(career):
    career([person(1, sharpness=40), person(2)], [(1, "ST")], [{1: 3.5, 2: 3}])
    assert better(planning.planning(None)) == [2]


def test_morale_tips_a_close_call(career):
    career([person(1, morale_value=4), person(2, morale_value=18)], [(1, "ST")], [{1: 3, 2: 3.25}])
    assert better(planning.planning(None)) == [2]


@pytest.mark.parametrize(("changes", "bans"), [({"injured": True}, ()), ({"on_loan": True}, ()), ({}, (2,))])
def test_leaves_out_who_cannot_play(career, changes, bans):
    career([person(1), person(2, **changes)], [(1, "ST")], [{1: 1, 2: 5}], bans)
    assert better(planning.planning(None)) == []


def test_replaces_an_injured_starter_even_with_a_weaker_player(career):
    career([person(1, injured=True), person(2)], [(1, "ST")], [{1: 4, 2: 2}])
    place = planning.planning(None)["places"][0]
    assert (place["current_available"], place["better"][0]["id"]) == (False, 2)


def test_starters_are_not_moved_and_unknown_stars_are_not_judged(career):
    career([person(1), person(2), person(3)], [(1, "ST"), (2, "AMC")], [{1: 2, 2: 5}, {3: 5}])
    first, second = planning.planning(None)["places"]
    assert first["better"] == second["better"] == []


def test_depth_counts_cover_for_each_position(career):
    squad = [person(1), person(2), person(3), person(4, on_loan=True), person(5, on_loan=True, contract_club="Andere")]
    career(squad, [(1, "DC (left)"), (2, "DC (right)"), (3, "GK")],
           [{1: 4, 2: 3, 3: 1, 4: 4, 5: 3}, {1: 4, 2: 3, 3: 1, 4: 4, 5: 3}, {3: 3}])
    centre, keeper = planning.planning(None)["positions"]
    assert (centre["position"], centre["wanted"], [p["id"] for p in centre["players"]], centre["staying"]) == ("DC", 4, [1, 2, 5], 2)
    assert (keeper["wanted"], keeper["staying"]) == (2, 1)


def test_youth_level_is_no_cover(career):
    career([person(1), person(2)], [(1, "GK")], [{1: 0.5, 2: 0}])
    assert [p["id"] for p in planning.planning(None)["positions"][0]["players"]] == [1]


def test_a_player_covers_only_one_position(career):
    career([person(1), person(2), person(3)], [(1, "DM"), (2, "ST")], [{1: 3, 2: 3, 3: 3}, {2: 3}])
    midfield, attack = planning.planning(None)["positions"]
    assert ([p["id"] for p in attack["players"]], sorted(p["id"] for p in midfield["players"])) == ([2], [1, 3])
    assert [p["id"] for p in midfield["elsewhere"]] == [2]


def test_names_who_is_on_par(career):
    career([person(1), person(2), person(3)], [(1, "ST")], [{1: 3, 2: 3, 3: 2}])
    place = planning.planning(None)["places"][0]
    assert (place["better"], [p["id"] for p in place["on_par"]]) == ([], [2])


def test_rotates_in_nobody_who_has_played_a_lot(career, monkeypatch):
    career([person(1), person(2)], [(1, "ST")], [{1: 3, 2: 3}])
    monkeypatch.setattr(condition, "squad_condition", lambda bridge: {"players": [
        {"id": 2, "injury": None, "bans": [], "match_load": "3 Spiele (267/270 Minuten) in letzten 14 Tagen"}]})
    assert planning.planning(None)["places"][0]["on_par"] == []


@pytest.mark.parametrize(("changes", "day", "out"), [
    ({"trialist": True, "not_eligible": "trial"}, None, "trial"), ({"not_eligible": "ineligible"}, None, "ineligible"),
    ({"not_eligible": "international", "away_until": "2026-10-26"}, "2026-10-26T15:00:00", "international"),
    ({"not_eligible": "international", "away_until": "2026-10-26"}, "2026-10-27T15:00:00", None),
    ({"not_eligible": "international", "away_until": None}, "2026-10-27", "international")])
def test_leaves_out_whom_the_game_does_not_let_play(career, monkeypatch, changes, day, out):
    career([person(1), person(2, **changes)], [(1, "ST")], [{1: 1, 2: 5}])
    monkeypatch.setattr(game, "next_match_day", lambda bridge: day)
    assert better(planning.planning(None)) == ([] if out else [2])
    assert planning.why_out(planning.squad_state(None)[2]) == out


def test_who_is_on_trial_is_no_cover(career):
    career([person(1), person(2, trialist=True)], [(1, "ST")], [{1: 3, 2: 3}])
    assert [p["id"] for p in planning.planning(None)["positions"][0]["players"]] == [1]
