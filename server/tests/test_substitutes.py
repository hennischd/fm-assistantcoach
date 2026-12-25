"""The plan for the changes on made-up players; the game isn't involved."""

from types import SimpleNamespace

import pytest

from cotrainer import matches, substitutes, suggestions
from cotrainer.bridge import BridgeError

FRESH = {"condition": 98, "sharpness": 95, "minutes_14_days": 90, "injury_risk_reason": None}
CLOSE_BY = {"opponent": "S", "date": "2026-09-01", "days": 3, "short": True}
LATER = {"opponent": "S", "date": "2026-09-05", "days": 7, "short": False}


def plan(starters, bench, days=1, after=LATER):
    """starters: (position, state) and bench: (points, state). Starters are 1, 2 and so on, the bench 21, 22 and so on."""
    states, points, eleven, others = {}, {}, [], []
    for number, (position, state) in enumerate(starters, 1):
        stamina = state.get("stamina", 14)
        states[number], points[number] = FRESH | state, 60
        place = SimpleNamespace(position=position, slot={"position_in_possession": position})
        eleven.append((place, {"id": number, "name": f"P{number}", "attributes": {43: stamina}}))
    for number, (worth, state) in enumerate(bench, 21):
        states[number], points[number] = FRESH | state, worth
        others.append({"id": number, "name": f"P{number}", "attributes": {43: 14}})
    return substitutes.plan(eleven, others, states, days, after, lambda player, place: {"total": points[player["id"]]})


def changes(found):
    return [(one["minute"], one["off"]["id"], one["on"]["id"]) for one in found["changes"]]


@pytest.mark.parametrize(("state", "codes", "minute"), [
    ({"condition": 65}, ["condition"], 60), ({"condition": 80}, ["condition"], 75), ({"minutes_14_days": 340}, ["minutes"], 60),
    ({"minutes_14_days": 250}, ["minutes"], 75), ({"minutes_14_days": 250, "condition": 80}, ["condition", "minutes"], 60),
    ({"stamina": 10}, ["stamina"], 75), ({"injury_risk_reason": "R"}, ["game_risk"], 75),
    # Lacking match practice is one weakness, even if the game names it as a risk as well.
    ({"injury_risk_reason": "R", "sharpness": 60}, ["game_risk", "sharpness"], 75)])
def test_who_comes_off_when(state, codes, minute):
    found = plan([("ML", state)], [(58, {})])
    assert changes(found) == [(minute, 1, 21)]
    assert [reason["code"] for reason in found["changes"][0]["reasons"]] == codes


def test_nobody_stands_out():
    assert plan([("GK", {"condition": 60}), ("ML", {}), ("DC", {"stamina": 8})], [(58, {})])["changes"] == []


def test_the_next_match_close_behind():
    starters = [("ML", {"minutes_14_days": 180}), ("MR", {"minutes_14_days": 250})]
    assert changes(plan(starters, [(58, {}), (57, {})])) == [(75, 2, 21)]
    assert changes(plan(starters, [(58, {}), (57, {})], after=CLOSE_BY)) == [(60, 2, 21), (75, 1, 22)]


def test_what_is_long_past_by_the_day_of_the_match():
    tired = [("ML", {"condition": 60, "minutes_14_days": 340})]
    found = plan(tired, [(58, {})], days=5)
    assert [reason["code"] for reason in found["changes"][0]["reasons"]] == ["minutes"] and not found["condition_counts"]
    assert plan(tired, [(58, {})], days=8)["changes"] == []


def test_leaves_one_change_and_the_most_worn_come_first():
    starters = [("ML", {"condition": 84 - number}) for number in range(3)] + [("MR", {"condition": 60, "minutes_14_days": 100 + number}) for number in range(3)]
    found = changes(plan(starters, [(60, {})] * 6))
    assert [(minute, off) for minute, off, _ in found] == [(60, 6), (60, 5), (75, 4), (75, 1)]
    assert len({on for _, _, on in found}) == 4


def test_who_can_come_on():
    tired = [("ML", {"condition": 60})]
    # Neither somebody worn nor somebody much weaker, and a clearly weaker one only for the end.
    found = plan(tired, [(60, {"minutes_14_days": 260}), (30, {})])
    assert found["changes"] == [] and found["without_cover"][0]["off"]["id"] == 1
    assert changes(plan(tired, [(42, {})])) == [(75, 1, 21)]
    # Close to each other, the one who needs match practice comes on.
    assert changes(plan(tired, [(58, {}), (55, {"minutes_14_days": 0, "sharpness": 60})])) == [(60, 1, 22)]


def test_short_appearances_when_nobody_is_worn():
    rusty = {"minutes_14_days": 0, "sharpness": 60}
    found = plan([("DC", {}), ("ML", {}), ("ST", {}), ("MR", {})], [(55, rusty), (50, rusty), (52, rusty), (59, {})])
    assert changes(found) == [(75, 2, 21), (75, 3, 23)]
    assert all(one["reasons"] == [] and one["on"]["needs_practice"] for one in found["changes"])


def test_the_match_after(monkeypatch):
    coming = [{"date": "2026-08-29T15:30:00", "opponent": "H"}, {"date": "2026-09-01T20:30:00", "opponent": "S"}, {"date": None, "opponent": "?"}]
    monkeypatch.setattr(matches, "matches", lambda bridge: {"upcoming": coming})
    assert substitutes.next_match(None, "2026-08-29T15:30:00") == {"opponent": "S", "date": "2026-09-01T20:30:00", "days": 3, "short": True}
    assert substitutes.next_match(None, "2026-09-01") is None and substitutes.next_match(None, None) is None

    def refuse(bridge):
        raise BridgeError("no")
    monkeypatch.setattr(matches, "matches", refuse)
    assert substitutes.next_match(None, "2026-08-29") is None


def test_the_live_view_keeps_to_the_plan_of_this_match():
    substitutes.remember("2026-08-29T15:30:00", "H", plan([("ST", {"condition": 60})], [(58, {})]))
    assert substitutes.planned("2026-08-29", "H") == {1: 21}
    assert substitutes.planned("2026-09-05", "S") == {}


def test_planned_substitutes_come_first_while_they_help():
    def person(number, position, condition):
        return {"id": number, "name": f"P{number}", "position_in_possession": position, "position_out_of_possession": position, "condition": condition,
                "rating": 6.9, "came_on": None, "came_off": None}

    def suggest(planned, condition=99):
        now = {"time": "62:00", "period": "SecondHalf", "goals_for": None, "goals_against": None, "team_stats": {}, "opponent_stats": {},
               "advice": [{"minute": 60, "suggestion": "P9 auswechseln, P22 einwechseln", "text": None}], "taken_off": [],
               "players": [person(9, "ST", 60)], "bench": [person(21, None, condition), person(22, None, 99)]}
        people = {21: {"positions": {"ST"}, "stars": 2}, 22: {"positions": {"ST"}, "stars": 3}}
        [found] = suggestions.suggest(now, {}, None, people, planned)["substitutions"]
        return found["on"]["id"], found["as_planned"], found["staff"]["why"]

    assert suggest({}) == (22, False, None)
    assert suggest({9: 21}) == (21, True, "planned")
    assert suggest({9: 21}, condition=65) == (22, False, None)
