"""The rotation over several matches on made-up players; the game isn't involved."""

import json
import re
from importlib import resources

import pytest

from cotrainer import game, league, matches, matchup, planning, ratings, rotation, tactics, talents
from cotrainer.bridge import BridgeError

PHASES = ratings.PHASES
SPOTS = ["GK", "DC", "ML", "ST"]
WEEKLY = ["2026-12-05", "2026-12-12", "2026-12-19", "2026-12-26"]
BUSY = ["2026-12-05", "2026-12-08", "2026-12-12", "2026-12-15"]


def person(number, spot, index):
    return {"id": number, "name": f"P{number}", "attributes": {},
            "roles": [{"phase": phase, "position": spot, "role": "R", "index": index} for phase in PHASES]}


@pytest.fixture
def plan(monkeypatch):
    """Starters 1 to 4 hold SPOTS with 60 points; more as (number, spot, points), states by number."""
    def run(days=WEEKLY, more=(), states=None, needy=(), changes=(), competitions=None, points=None, played=("2026-11-28", "2026-11-21"), friendlies=(),
            holders=None, table=True, broken=()):
        people = [person(number, spot, 60) for number, spot in enumerate(SPOTS, 1)] + [person(*one) for one in more]
        fit = {"available": True, "injured": False, "loaned_out": False, "condition": 100, "sharpness": 100, "minutes_14_days": 0, "injury_risk_reason": None}
        shown = {one["id"]: fit | (states or {}).get(one["id"], {}) for one in people}
        slots = [{"id": number, "name": f"P{number}", **{f"position_{phase}": spot for phase in PHASES}, **{f"role_{phase}": "R" for phase in PHASES}}
                 for number, spot in enumerate(SPOTS, 1)]
        competitions = competitions or ["Liga"] * len(days)
        monkeypatch.setattr(matchup, "suggest", lambda bridge: {
            "date": days[0], "opponent": "O0", "venue": "home",
            "lineup": [{"id": slot["id"], "name": slot["name"], "position_in_possession": slot["position_in_possession"], "total": 60, "instead_of": None}
                       | (holders or {}).get(slot["id"], {}) for slot in slots],
            "substitutions": {"changes": list(changes), "without_cover": []}})
        monkeypatch.setattr(matches, "matches", lambda bridge: {
            "team": "Us", "played": [{"date": day, "competition": "Liga", "friendly": False} for day in reversed(played)],
            "upcoming": [{"date": day, "opponent": f"O{number}", "competition": competitions[number], "venue": "home", "friendly": number in friendlies}
                         for number, day in enumerate(days[:3])]})
        monkeypatch.setattr(league, "next_matches", lambda bridge: [
            {"date": day, "competition": competitions[number], "home": "Us", "away": f"O{number}"} for number, day in enumerate(days)])
        monkeypatch.setattr(league, "league_name", lambda bridge: "Liga")

        def standings(bridge):
            if not table:
                raise BridgeError("no")
            return {"table": [{"team": team, "played": 10, "points": worth} for team, worth in ({"Us": 20} | (points or {})).items()]}
        monkeypatch.setattr(league, "table", standings)
        monkeypatch.setattr(game, "status", lambda bridge: {"game_date": "2026-12-04"})
        monkeypatch.setattr(talents, "talents", lambda bridge: {"players": [{"id": number, "steps": ["play"]} for number in needy]})
        monkeypatch.setattr(planning, "squad_state", lambda bridge: shown)
        monkeypatch.setattr(ratings, "recent", lambda bridge: {"players": people})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": slots})

        def refuse(bridge):
            raise BridgeError("no")
        for module, name in broken:
            monkeypatch.setattr(module, name, refuse)
        return rotation.rotation(None)
    return run


def rests(found):
    return [[(one["id"], one["instead"]["id"]) for one in match["rests"]] for match in found["matches"]]


def plans(found, number):
    return [cell["plan"] for cell in next(one for one in found["players"] if one["id"] == number)["plans"]]


BENCH = [(11, "GK", 59), (12, "DC", 59), (13, "ML", 55), (14, "ST", 45)]


def test_nobody_has_to_rest_with_a_week_between_the_matches(plan):
    found = plan(more=BENCH, states={number: {"minutes_14_days": 180} for number in (1, 2, 3, 4)})
    assert rests(found) == [[], [], [], []] and not any(match["early"] for match in found["matches"])
    # One match drops out of the 14 days for each that is added.
    assert [cell["minutes_before"] for cell in found["players"][0]["plans"]] == [180] * 4


def test_says_why_nobody_has_to_rest(plan):
    found = plan(more=[*BENCH, (20, "ST", 40), (21, "GK", 40)], states={3: {"minutes_14_days": 200}, 20: {"minutes_14_days": 267}, 21: {"minutes_14_days": 267}})
    assert found["calm"] == {"days": 7, "most_minutes": 200, "limit": 240}
    # Worn from matches elsewhere: not in the eleven, and no help from the bench.
    assert found["matches"][0]["avoid"] == [{"id": 20, "name": "P20", "reasons": [{"code": "minutes", "minutes": 267}]}]
    assert not any(match["avoid"] for match in found["matches"][1:])
    assert plan(BUSY, BENCH, {3: {"minutes_14_days": 180}})["calm"] is None and plan(WEEKLY[:1])["calm"] is None


def test_who_rests_when_matches_come_close_together(plan):
    found = plan(BUSY, BENCH, {number: {"minutes_14_days": 180} for number in (1, 2, 3, 4)})
    second = found["matches"][1]
    # The keeper plays on, and nobody steps in who is much weaker.
    assert rests(found)[1] == [(2, 12), (3, 13)]
    assert [reason["code"] for reason in second["rests"][0]["reasons"]] == ["minutes", "short_break"]
    assert second["rests"][0]["reasons"][0]["minutes"] == 180 and second["rests"][0]["reasons"][1]["days"] == 3
    assert [(one["id"], one["minute"]) for one in second["early"]] == [(4, 60)]
    assert plans(found, 2)[:2] == ["start", "rest"] and plans(found, 1) == ["start"] * 4
    # Coming off early counts as such later on.
    assert found["matches"][2]["days"] == 4 and next(one for one in found["players"] if one["id"] == 4)["plans"][2]["minutes_before"] == 150 + 90


def test_only_as_many_changes_as_a_match_allows(plan, monkeypatch):
    monkeypatch.setattr(rotation, "_OFF", [60, 75])
    second = plan(BUSY[:2], states={number: {"minutes_14_days": 180 + 10 * number} for number in (2, 3, 4)})["matches"][1]
    assert [(one["id"], one["minute"]) for one in second["early"]] == [(4, 60), (3, 75)] and [one["id"] for one in second["worn_too"]] == [2]


def test_a_plan_never_uses_somebody_twice(plan):
    found = plan(BUSY, BENCH + [(15, "ST", 58)], {number: {"minutes_14_days": 270} for number in (1, 2, 3, 4)}, needy=[13, 15])
    for match in found["matches"]:
        ids = [one["id"] for one in match["lineup"]]
        assert len(set(ids)) == len(ids) == 4
        assert not set(ids) & {one["id"] for one in match["rests"]}


@pytest.mark.parametrize(("rival", "expected"), [(20, []), (50, [(3, 13)])])
def test_keeps_the_eleven_together_in_a_match_that_counts(plan, rival, expected):
    found = plan(BUSY[:2], [(13, "ML", 53)], {3: {"minutes_14_days": 180}}, points={"O1": rival})
    assert found["matches"][1]["importance"] == ({"level": "high", "why": "rival"} if not expected else {"level": "normal", "why": "league"})
    assert rests(found)[1] == expected


def test_rests_before_the_match_that_counts(plan):
    days = ["2026-12-05", "2026-12-12", "2026-12-15"]
    tired = {3: {"minutes_14_days": 90}}
    # Two matches in the 14 days before are fine, unless a rival waits three days later.
    assert rests(plan(["2026-12-05", "2026-12-10", "2026-12-13"], BENCH, tired, played=["2026-11-28"]))[1] == []
    found = plan(["2026-12-05", "2026-12-10", "2026-12-13"], BENCH, tired, played=["2026-11-28"], points={"O2": 21})
    [one] = found["matches"][1]["rests"]
    assert one["id"] == 3 and one["reasons"][1] == {"code": "saved_for", "opponent": "O2", "days": 3}
    assert rests(plan(days, BENCH, tired))[1] == []


def test_importance(plan):
    found = plan(more=BENCH, competitions=["Liga", "Pokal", "Test", "Test"], friendlies=[2])
    # The game's list of the season ends after three matches; the fourth is a friendly by its competition.
    assert [match["importance"]["why"] for match in found["matches"]] == ["league", "cup", "friendly", "friendly"]
    found = plan(more=BENCH, table=False)
    assert found["matches"][0]["importance"] == {"level": "normal", "why": "unknown"} and found["unreadable"] == ["table"]


def test_talents_get_the_match_where_it_costs_little(plan):
    found = plan(more=[(13, "ML", 56), (14, "ST", 40)], needy=[13, 14])
    # One start is enough, and nobody much weaker is pushed in.
    assert rests(found) == [[], [(3, 13)], [], []]
    assert found["matches"][1]["rests"][0]["reasons"] == [{"code": "talent", "name": "P13"}]
    assert plans(found, 14) == ["bench"] * 4
    assert rests(plan(more=[(13, "ML", 56)], needy=[13], points={"O1": 20, "O2": 20}))[1:] == [[], [], [(3, 13)]]
    assert rests(plan(more=[(14, "ST", 46)], needy=[14], friendlies=[2]))[1:] == [[], [(4, 14)], []]


def test_the_injured_return(plan):
    injury = {"available": False, "injured": True, "expected_absence": "9 Tage - 2 Wochen", "shortest_absence_days": 9}
    found = plan(["2026-12-05", "2026-12-14", "2026-12-19", "2026-12-26"], [(13, "ML", 80)], {13: injury})
    # Not before the upper end of the time, and first on the bench.
    assert plans(found, 13) == ["injured", "maybe_back", "back", "start"]
    assert found["matches"][2]["back"] == [{"id": 13, "name": "P13"}]
    assert found["matches"][1]["out"] == [{"id": 13, "name": "P13", "reason": "maybe_back", "expected_absence": "9 Tage - 2 Wochen"}]


@pytest.mark.parametrize(("text", "days"), [
    ("9 Tage - 3 Wochen", 21), ("7 - 9 Monate", 270), ("1 Tag", 1), ("10 days - 2 weeks", 14), ("2 semaines", None), (None, None)])
def test_longest_absence(text, days):
    assert rotation.longest_absence(text) == days


def test_bans_count_in_their_competition(plan):
    ban = {"available": False, "bans": [{"scope": "Liga", "matches_remaining": 2}]}
    found = plan(more=[(13, "ML", 80)], states={13: ban}, competitions=["Liga", "Pokal", "Liga", "Liga"])
    assert plans(found, 13) == ["banned", "start", "banned", "start"]
    ban["bans"][0].update(scope="All", matches_remaining=1)
    assert plans(plan(more=[(13, "ML", 80)], states={13: ban}), 13) == ["banned", "start", "start", "start"]


def test_the_next_match_is_the_suggested_eleven_with_its_changes(plan):
    change = {"minute": 60, "off": {"id": 3, "name": "P3", "position": "ML", "points": 60}, "on": {"id": 13, "name": "P13"},
              "reasons": [{"code": "stamina", "stamina": 9}]}
    spared = {"id": 20, "name": "P20", "total": 50, "out": None}
    found = plan(more=[*BENCH, (20, "ST", 70)], changes=[change], states={20: {"minutes_14_days": 300}}, holders={4: {"instead_of": spared}})
    first = found["matches"][0]
    assert (first["early"][0]["id"], first["early"][0]["on"]["id"], first["early"][0]["minute"]) == (3, 13, 60)
    assert first["rests"][0]["id"] == 20 and first["rests"][0]["instead"]["id"] == 4
    assert (plans(found, 3)[0], plans(found, 13)[0], plans(found, 20)[0]) == ("early", "comes_on", "rest")
    assert next(one for one in found["players"] if one["id"] == 13)["plans"][1]["minutes_before"] == 30


def test_does_without_what_the_game_leaves_open(plan):
    found = plan(more=BENCH, broken=[(league, "next_matches"), (talents, "talents")])
    # The season's own list names three.
    assert len(found["matches"]) == 3 and found["unreadable"] == ["talents"]


@pytest.mark.parametrize("language", ["de", "en"])
def test_the_page_has_words_for_everything(language):
    texts = json.loads((resources.files("cotrainer") / f"page/lang/{language}.json").read_text(encoding="utf-8"))["rotation"]
    assert set(texts["plans"]) == set(rotation.PLANS) and set(texts["reasons"]) == set(rotation.REASONS)
    assert set(texts["importance"]) == set(rotation.WHY)
    assert re.findall(r"{\w+}", texts["reasons"]["talent"])


def test_on_trial_and_away_with_the_national_team(plan):
    more = [(13, "ML", 80)]
    trial = {"available": False, "trialist": True, "not_eligible": "trial"}
    # Without any part in the plan they have no line of their own.
    assert [one["reason"] for match in plan(more=more, states={13: trial})["matches"] for one in match["out"]] == ["trial"] * 4
    # A friendly is open to them.
    assert plans(plan(more=more, states={13: trial}, friendlies=[1], competitions=["Liga", "Test", "Liga", "Liga"]), 13) == ["trial", "start", "trial", "trial"]
    away = {"available": False, "not_eligible": "international", "away_until": "2026-12-12"}
    found = plan(more=more, states={13: away})
    assert plans(found, 13) == ["international", "international", "start", "start"]
    assert found["matches"][0]["out"] == [{"id": 13, "name": "P13", "reason": "international", "expected_absence": None}]
