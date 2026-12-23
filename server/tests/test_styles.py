"""The style check on made-up players; the game isn't involved."""

import pytest

from cotrainer import lineup, profile, schedule, styles, tactics
from cotrainer.bridge import BridgeError

PLACES = ["GK", "DR", "DC (right)", "DC (left)", "DL", "DM", "MC (right)", "MC (left)", "AMR", "AML", "ST"]
SHORT = {"passing": "PassingStyleShorter", "tempo": "LowerTempo"}
RUNNING = {36, 43, 25, 39}  # what pressing_intensity leans on


@pytest.fixture
def check(monkeypatch):
    def run(weak=RUNNING, instructions=SHORT, values=None, stars=None, advised=("WingPlay",)):
        def recommended(bridge):
            if advised is None:
                raise BridgeError("not allowed")
            return list(advised)

        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {
            "name": "T", "style": "S", "team_instructions": instructions, "lineup": [
                {"id": number, "position_in_possession": place, "position_out_of_possession": place,
                 "role_in_possession": "R", "role_out_of_possession": "R"} for number, place in enumerate(PLACES)]})
        monkeypatch.setattr(tactics, "recommended_styles", recommended)
        monkeypatch.setattr(tactics, "phase", lambda bridge, in_possession: (None, [
            {"PlayerFromTeamSelectionIndex.UniqueId": number, "PositionValue": 4, "RoleValue": 1} for number in range(11)]))
        monkeypatch.setattr(schedule, "learned", lambda bridge: {"pressing_intensity": 55})
        monkeypatch.setattr(profile, "squad_attributes", lambda bridge: {number: {
            "name": f"P{number}", "names": {n: f"A{n}" for n in range(47)},
            "values": {n: 8 if n in weak else 13 for n in range(47)} | (values or {})} for number in range(11)})
        monkeypatch.setattr(lineup, "role_rows", lambda bridge, position, in_possession: [{"values": {"UniqueId": number, lineup.ROLES: [
            {"TacticsRoleID": role, "TacticsRoleName": f"Role {role}", "CurrentAbilityStars": {"MinValue": value, "MaxValue": value}}
            for role, value in (stars or {1: 15, 2: 16, 3: 17}).items()]}} for number in range(11)])
        return styles.style_check(None)
    return run


def test_ranks_the_styles_by_what_they_ask_for(check):
    result = check()
    assert result["current"] == "possession"
    assert result["styles"][-1]["style"] == "gegenpress"
    assert not any(item["clearly_better"] for item in result["styles"])  # the user's own is already as good as any
    assert result["styles"][-1]["gaps"][0]["average"] == 8
    assert result["recommended_by_game"] == ["WingPlay"]


def test_names_what_suits_clearly_better(check):
    result = check(weak={18, 23, 22, 37, 29})
    assert {item["style"] for item in result["styles"] if item["clearly_better"]} == {"gegenpress", "counter"}
    own = next(item for item in result["styles"] if item["style"] == "possession")
    assert not own["clearly_better"]
    assert not {item["attribute_id"] for item in own["strengths"]} & {item["attribute_id"] for item in own["gaps"]}


def test_weak_areas_with_a_better_role(check):
    area = next(area for area in check()["areas"] if area["session"] == "pressing_intensity")
    assert area["learned"] == 55 and area["hardly_used"] and area["phase"] == "out_of_possession"
    assert area["held_back_by"][0]["better_role"] == {"role": "Role 3", "stars": 3.5, "stars_now": 2.5}


@pytest.mark.parametrize("stars", [{1: 17, 2: 15}, {1: -1, 2: 17}])
def test_no_role_without_a_real_gain(check, stars):
    assert all(player["better_role"] is None for area in check(stars=stars)["areas"] for player in area["held_back_by"])


def test_manages_without_the_games_advice_or_numbers(check):
    assert check(advised=None)["recommended_by_game"] == []
    result = check(values=dict.fromkeys(range(47), "8-12"))
    assert all(item["average"] is None for item in result["styles"]) and result["areas"] == []


@pytest.mark.parametrize(("instructions", "style"), [
    ({}, None), ({"passing": "PassingStyleShorter", "tempo": "HigherTempo"}, "vertical"),
    ({"pressing": "PressingIntensityHigher"}, "gegenpress"),
    ({"attacking_transition": "AttackingTransitionCounter"}, "counter"),
    ({"width": "TeamWidthWider"}, "wings"), ({"passing": "PassingStyleDirect"}, "direct"),
    # What the user's 4-3-3 presses with is still a possession game.
    (SHORT | {"pressing": "PressingIntensityHigher", "defensive_transition": "DefenceTransitionCounterpress"}, "possession")])
def test_recognises_the_users_style(instructions, style):
    assert styles._current(instructions) == style


def test_every_style_counts_the_whole_team():
    places = {place.split(" ")[0] for place in PLACES} - {"GK"}
    for style, asked in styles.STYLES.items():
        assert places <= set().union(*(positions for positions, _ in asked)), style


def test_one_players_value_is_no_strength_of_the_team(check):
    for item in check(values={45: 20, 5: 20})["styles"]:
        assert not {45, 5} & {attribute["attribute_id"] for attribute in [*item["strengths"], *item["gaps"]]}
