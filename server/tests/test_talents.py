"""How the young players come along, on made-up answers; the game isn't involved."""

import json

import pytest

from cotrainer import history, matches, outlook, player, ratings, talents


def person(number, **changes):
    return {"id": number, "name": f"P{number}", "age": 19, "injured": False, "expected_absence": None, "borrowed": False, "loaned_out": False,
            "contract_until": "2030-06-30", "ability_stars": 2, "potential_stars": 4, "growth": 2, "leaving": [], "counts_at": None} | changes


@pytest.fixture
def look(monkeypatch):
    """arrows as {player: (rising, falling)}, kept as {player: (days, change)}, minutes as {player: minutes}."""
    def run(*people, arrows=None, kept=None, minutes=None, played=10, loans=(), positions=()):
        monkeypatch.setattr(history, "record", lambda bridge: None)
        monkeypatch.setattr(outlook, "outlook", lambda bridge: {"game_date": "2026-12-01", "players": list(people), "positions": list(positions), "unreadable": []})
        monkeypatch.setattr(history, "recent_changes", lambda bridge, span: {
            number: {"since": "", "until": "", "days": days, "change": change} for number, (days, change) in (kept or {}).items()})
        monkeypatch.setattr(ratings, "squad_attributes", lambda bridge: {
            number: {"rising": up, "falling": down} for number, (up, down) in (arrows or {}).items()})
        monkeypatch.setattr(player, "season", lambda bridge: {"players": [
            {"id": number, "minutes": value, "average_rating": 7.0} for number, value in (minutes or {}).items()]})
        monkeypatch.setattr(player, "out_on_loan", lambda bridge: {"players": [
            {"name": name, "club": "X", "until": None, "appearances": count, "average_rating": None} for name, count in loans]})
        monkeypatch.setattr(matches, "matches", lambda bridge, include_friendlies: {"played": [{}] * played})
        return talents.talents(None)
    return run


@pytest.mark.parametrize(("kept", "arrows", "injured", "trend", "early"), [
    (None, (0, 0), False, "open", True), (None, (5, 1), False, "up", True), (None, (1, 5), False, "down", True),
    # A few days prove nothing, however much changed.
    ((27, 9), (0, 0), False, "open", True), ((28, 2), (0, 9), False, "up", False), ((90, -2), (9, 0), False, "down", False),
    ((90, 1), (2, 0), False, "flat", False), ((90, 0), (4, 0), False, "up", False),
    # Who is injured isn't standing still.
    ((90, 0), (0, 0), True, "injured", False), ((90, -5), (0, 9), True, "injured", False), ((90, 3), (0, 0), True, "up", False)])
def test_trend(look, kept, arrows, injured, trend, early):
    [one] = look(person(1, injured=injured), arrows={1: arrows}, kept={1: kept} if kept else {}, minutes={1: 900})["players"]
    assert (one["trend"], one["first_impression"]) == (trend, early)


@pytest.mark.parametrize(("changes", "minutes", "played", "steps"), [
    ({"counts_at": "ST"}, 100, 10, ["play"]), ({"counts_at": "ST"}, 225, 10, []), ({"counts_at": "ST"}, 0, 4, []),
    ({}, 100, 10, ["loan"]), ({}, 500, 10, []), ({}, 90, 4, ["loan"]), ({}, 0, 0, ["loan"]),
    # Minutes in the second team aren't known, which isn't the same as none.
    ({}, None, 10, ["second_team"]), ({"counts_at": "ST"}, None, 10, []),
    ({"borrowed": True}, 0, 10, []), ({"borrowed": True, "counts_at": "ST"}, 0, 10, ["play"]),
    ({"growth": 0}, 0, 10, []), ({"growth": None}, 0, 10, []), ({"injured": True}, 0, 10, ["recover"]),
    ({"leaving": [{"reason": "contract", "year": 1}]}, 900, 10, ["renew"])])
def test_who_needs_matches(look, changes, minutes, played, steps):
    [one] = look(person(1, **changes), minutes={} if minutes is None else {1: minutes}, played=played)["players"]
    assert one["steps"] == steps


@pytest.mark.parametrize(("covered", "minutes", "steps", "now"), [
    # The gap is there today: the next in line stays and plays, whoever is behind may go on loan.
    ([1, 1, 1], 0, (["play"], ["loan"]), True), ([1, 1, 1], 900, (["keep"], []), True), ([1, 1, 1], None, (["keep"], ["second_team"]), True),
    # It only opens later: a loan until then is fine.
    ([2, 2, 1], 0, (["loan"], ["loan"]), False)])
def test_who_is_needed_today_is_not_lent_out(look, covered, minutes, steps, now):
    people = [person(1), person(2)]
    away = person(3, loaned_out=True)
    found = look(*people, minutes={} if minutes is None else {1: minutes, 2: minutes},
                 positions=[{"position": "ST", "covered": covered, "wanted": 2, "successors": [away, *people]}])
    by_id = {one["id"]: one for one in found["players"]}
    assert (by_id[1]["steps"], by_id[2]["steps"]) == steps
    assert (by_id[1]["steps_up"], by_id[2]["steps_up"]) == ([{"position": "ST", "now": now}], [{"position": "ST", "now": False}])


def test_training_for_those_who_stand_still(look):
    people = [person(1), person(2, growth=0.2), person(3, injured=True), person(4, loaned_out=True)]
    found = look(*people, kept={number: (60, 0) for number in range(1, 5)}, minutes=dict.fromkeys(range(1, 5), 900))
    assert {one["id"]: one["steps"] for one in found["players"]} == {1: ["train"], 2: [], 3: ["recover"], 4: []}
    # The arrows alone are no reason to change anything.
    assert look(person(1), arrows={1: (0, 9)}, minutes={1: 900})["players"][0]["steps"] == []


def test_loans(look):
    lent = [person(number, loaned_out=True) for number in (1, 2, 3)]
    # The first team's list keeps those on loan too; its minutes aren't theirs at the other club.
    found = look(*lent, person(4, loaned_out=True, name="P3"), minutes={1: 0, 2: 0}, loans=[("P1", 2), ("P2", 3), ("P3", 0), ("Q", 1)])
    assert {one["id"]: one["steps"] for one in found["players"]} == {1: ["check_loan"], 2: [], 3: [], 4: []}
    assert found["players"][0]["playing"] is None and found["other_loans"] == ["Q"]
    # Two of the same name can't be told apart.
    assert [one["loan"] for one in found["players"] if one["name"] == "P3"] == [None, None]


def test_only_the_young_and_those_to_act_on_first(look):
    people = [person(1, age=24), person(2, age=None), person(3, age=23), person(4), person(5, injured=True)]
    found = look(*people, minutes={3: 900, 4: 0, 5: 0}, arrows={3: (9, 0)})
    assert [one["id"] for one in found["players"]] == [4, 3, 5]


def test_recent_changes(monkeypatch, tmp_path):
    career = {"career_loaded": True, "game_date": "2026-12-01T00:00:00", "manager": "M", "club": "C"}
    monkeypatch.setattr(history, "status", lambda bridge: career)
    path = history.file(career)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({
        "2026-08-22": {"1": {"mental/A": 5}}, "2026-08-30": {"1": {"mental/A": 8}}, "2026-11-30": {"1": {"mental/A": 10}, "2": {"mental/A": 3}},
        "2026-12-05": {"1": {"mental/A": 20}}}))
    # From the last day before the span, and nothing from the future of the loaded save.
    assert history.recent_changes(None, 90) == {1: {"since": "2026-08-30", "until": "2026-11-30", "change": 2, "days": 92}}
    monkeypatch.setattr(history, "status", lambda bridge: career | {"game_date": None})
    assert history.recent_changes(None, 90) == {}
