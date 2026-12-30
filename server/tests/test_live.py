"""The match being played, in the shape the game gave at half-time of a real one. Names are made up."""

import pytest

from conftest import row
from cotrainer import league, live
from cotrainer.bridge import BridgeError
from cotrainer.reads import unchecked

HEAD = {
    "FixtureDate": "2026-08-29", "Competition.Name": "Liga", "HomeTeam.UniqueId": 916, "HomeTeam.Name": "SC", "AwayTeam.UniqueId": 5,
    "AwayTeam.Name": "TSG", "MatchTime": "45:00", "MatchStatePeriod": "HalfTime", "MatchHomeScore": 1, "MatchAwayScore": 0}
ADVICE = [
    {"AnalysisFeedbackMinute": 23, "Text": "RB – BMG 2:0", "PropertyValue": []},
    {"AnalysisFeedbackMinute": 30, "Text": "Neun ist müde.", "Description": "Zwölf einwechseln", "PropertyValue": {}}]


def game_with(answers, head=HEAD, own=916):
    def person(number, **more):
        return row({"UniqueId": number, "player.Player.Name": f"P{number}", "player.IsSub": False, "player.Condition": 90,
                    "player.CameOnMinute": 0, "player.CameOffMinute": 0} | more)

    def place(number, position):
        return row({"PlayerFromTeamSelectionIndex.UniqueId": number, "PlayerFromTeamSelectionIndex.Name": f"P{number}", "PositionValue": position, "PositionRole": 0})

    def get(q):
        if q.get("base") == ["Team.Tactic"]:
            return 200, row({"MentalityString": "Offensiv", "Tempo": 1, "TacticWidth": 2})
        if "list" in q and q["root"] == ["Human"]:
            return 200, {"items": [row({"UniqueId": 12, "PositionCombinedString": "ST (Z)", "CoachCurrentAbilityStarRange": {"MinValue": 16, "MaxValue": 16}})]}
        if q["root"] == ["Human"]:
            return 200, row({"Team.UniqueId": own})
        contexts, props = q.get("ctx", []), q["props"][0]
        if "list" in q:
            return 200, {"items": {
                "Incidents": [row({"IncidentType": 38, "TimeString": "9'", "Player.Name": "P8"}, pending=["Player2.Name"]),
                              row({"IncidentType": 1, "TimeString": "29'", "Player.Name": "P9", "Player2.Name": "P8"}),
                              row({"IncidentType": 99, "TimeString": "30'"})],
                "PlayerMatchStats": [row({"Player.UniqueId": 9, "TotalRating": 7.599999, "Goals": 1, "ExpectedGoals": 0.4567}),
                                     row({"Player.UniqueId": 7, "TotalRating": 6.5, "Goals": 0})],
                "MatchPlayers": [person(9, **{"player.Condition": 58}), person(8), person(7, **{"player.CameOffMinute": 40}), person(12), person(50)],
            }[q["list"][0]]}
        if q.get("base") == ["Tactic"]:
            if props == "FormationName":
                return 200, row({"FormationName": "4-3-3" if "InPossession:true" in contexts else "4-1-4-1"})
            if q["each"] == ["TeamSelectionIndex:11:20"]:
                return 200, {"items": [place(12, 0), row({"PositionValue": 0, "PositionRole": 0}, pending=["PlayerFromTeamSelectionIndex.UniqueId"])]}
            return 200, {"items": [place(8, 128), place(9, 16384 if "InPossession:true" in contexts else 512)]}
        if props == "Stats":
            return 200, row({"Stats": {"TotalShots": 18 if "isHomeTeam:true" in contexts else 7, "ExpectedGoals": 1.3189976}})
        if props == "MatchMomentum":
            return 200, row({"MatchMomentum": {"PerformanceSummary": "Besser im Spiel.\n\n"}})
        return 200, row({"MatchDugoutTimelineEvents": ADVICE} if props == "MatchDugoutTimelineEvents" else head)

    answers["/get"] = get
    answers["/names"] = lambda q: (200, {"1": "LowerTempo", "2": "TeamWidthNone"})
    answers["/enums"] = lambda q: (200, {q["types"][0]: {}})


def test_current_match(fake):
    bridge, answers, _ = fake
    game_with(answers)
    now = live.current(bridge)
    assert (now["running"], now["venue"], now["opponent"], now["period"], now["goals_for"], now["goals_against"]) == (True, "home", "TSG", "HalfTime", 1, 0)
    assert (now["team_stats"]["shots"], now["opponent_stats"]["shots"], now["team_stats"]["xg"]) == (18, 7, 1.32)
    assert [(one["event"], one["player"], one["assist"], one["own_player"]) for one in now["events"]] == [
        ("booking", "P8", None, True), ("goal", "P9", "P8", True)]
    assert now["advice"] == [{"minute": 30, "text": "Neun ist müde.", "suggestion": "Zwölf einwechseln"}]
    striker = now["players"][1]
    assert (striker["name"], striker["condition"], striker["rating"], striker["position_in_possession"], striker["position_out_of_possession"]) == (
        "P9", 58, 7.59, "ST", "ML")
    assert [player["id"] for player in now["bench"]] == [12]
    assert [(player["id"], player["came_off"]) for player in now["taken_off"]] == [(7, 40)]
    assert [player["id"] for player in now["opponent_players"]] == [50]
    assert now["formations"] == {"in_possession": "4-3-3", "out_of_possession": "4-1-4-1"}
    (change,) = now["suggestions"]["substitutions"]
    assert (change["off"]["name"], change["reasons"], change["on"]) == ("P9", ["tired"], {"id": 12, "name": "P12", "condition": 90, "stars": 3})
    assert now["suggestions"]["unread"] == []


RULE = "Von bis zu 12 Spielern auf der Bank können in 3 Wechselzeitpunkten maximal 5 eingesetzt werden"


def after_changes(answers, on, off, rule=RULE, stats=()):
    """As the game answered in a real match: everybody keeps their slot, only the position moves on to who came on. A twelfth
    substitute has no slot that may be read and shows up in the statistics alone."""
    game_with(answers, head=HEAD | {"MatchTime": "81:26", "MatchStatePeriod": "SecondHalf"})
    whole = answers["/get"]

    def slot(number, position):
        return row({"PlayerFromTeamSelectionIndex.UniqueId": number, "PlayerFromTeamSelectionIndex.Name": f"P{number}", "PositionValue": position, "PositionRole": 0})

    def get(q):
        if q.get("base") == ["Team.NextFixture"]:
            return 200, row({name: HEAD[name] for name in ("FixtureDate", "HomeTeam.Name", "AwayTeam.Name")} | {"MatchRules.SubstituteString": [rule]})
        if q.get("list") == ["MatchPlayers"]:
            return 200, {"items": [row({
                "UniqueId": number, "player.Player.Name": f"P{number}", "player.Condition": 60 if number < 12 else 95,
                "player.CameOnMinute": on.get(number, 0), "player.CameOffMinute": off.get(number, 0)}) for number in (*range(1, 24), 50)]}
        if q.get("list") == ["PlayerMatchStats"]:
            return 200, {"items": [row({"Player.UniqueId": number, "TotalRating": 6.9}) for number in (*range(1, 12), *on, *stats)]}
        if q.get("each") == ["TeamSelectionIndex:0:10"]:
            return 200, {"items": [slot(number, 0 if number in off else 1 if number == 1 else 16384) for number in range(1, 12)]}
        if q.get("each") == ["TeamSelectionIndex:11:20"]:
            return 200, {"items": [slot(number, 16384 if number in on else 0) for number in range(12, 22)]}
        return whole(q)

    answers["/get"] = get


def test_after_five_changes_none_is_suggested(fake):
    bridge, answers, _ = fake
    on, off = {15: 55, 16: 67, 17: 67, 19: 78, 23: 67}, {2: 67, 3: 67, 4: 78, 8: 67, 9: 55}
    after_changes(answers, on, off)
    now = live.current(bridge)
    assert {one["id"] for one in now["players"]} == {1, 5, 6, 7, 10, 11, *on}
    assert {one["id"] for one in now["bench"]} == {12, 13, 14, 18, 20, 21}
    assert {one["id"] for one in now["taken_off"]} == set(off)
    assert next(one for one in now["players"] if one["id"] == 15)["position_in_possession"] == "ST"
    assert next(one for one in now["players"] if one["id"] == 23)["name"] == "P23"
    found = now["suggestions"]
    assert (found["changes_made"], found["substitutions"], found["no_changes"]) == (5, [], "changes")


def test_after_three_windows_none_is_suggested(fake):
    bridge, answers, _ = fake
    after_changes(answers, {15: 55, 16: 67, 17: 78}, {2: 55, 3: 67, 4: 78})
    found = live.current(bridge)["suggestions"]
    assert (found["changes_made"], found["substitutions"], found["no_changes"]) == (3, [], "windows")


def test_the_rule_comes_from_the_match(fake):
    bridge, answers, _ = fake
    after_changes(answers, {15: 55, 16: 67, 17: 78}, {2: 55, 3: 67, 4: 78}, rule="Maximal 7")
    found = live.current(bridge)["suggestions"]
    assert (found["changes_allowed"], found["windows_allowed"], len(found["substitutions"])) == (7, None, 3)
    assert not {2, 3, 4} & {one["off"]["id"] for one in found["substitutions"]}


def test_suggestions_ask_for_the_squad_once_a_match(fake):
    bridge, answers, requests = fake
    game_with(answers)
    live.current(bridge)
    live.current(bridge)
    assert sum(query.get("list") == ["Team.FilteredPlayers"] for _, query in requests) == 1
    assert not [found for path, query in requests if path == "/get"
                if (found := unchecked([(name, value) for name, given in query.items() for value in given]))]
    assert sum(query.get("base") == ["Team.Tactic"] for _, query in requests) == 2


def test_live_numbers_come_even_if_the_tactic_cannot_be_read(fake):
    bridge, answers, _ = fake
    game_with(answers)
    whole = answers["/get"]
    answers["/get"] = lambda q: (400, "no") if q["root"] == ["Human"] and ("list" in q or "base" in q) else whole(q)
    now = live.current(bridge)
    assert now["goals_for"] == 1
    assert now["suggestions"]["unread"] == ["tactic", "squad"]
    assert now["suggestions"]["substitutions"][0]["on"] is None


@pytest.mark.parametrize("time, period, summed_up", [("00:59", "FirstHalf", False), ("44:10", "HalfTime", True), ("45:00", "HalfTime", True), ("61:12", "SecondHalf", True)])
def test_sums_up_the_first_half_only_once_it_is_over(fake, time, period, summed_up):
    bridge, answers, _ = fake
    game_with(answers, head=HEAD | {"MatchTime": time, "MatchStatePeriod": period})
    assert live.current(bridge)["summary"] == ("Besser im Spiel." if summed_up else None)


def test_away_the_sides_swap(fake):
    bridge, answers, _ = fake
    game_with(answers, own=5)
    now = live.current(bridge)
    assert (now["venue"], now["opponent"], now["goals_for"], now["team_stats"]["shots"]) == ("away", "SC", 0, 7)


@pytest.mark.parametrize("answer", [(400, "No root binding named 'Match'. See /bindings for the available ones."), (200, row({}, pending=["MatchTime"]))])
def test_no_match_open(fake, answer):
    bridge, answers, _ = fake
    answers["/get"] = lambda q: answer
    assert live.current(bridge) == {"running": False}


def test_someone_elses_match_is_refused(fake):
    bridge, answers, _ = fake
    game_with(answers, own=1)
    with pytest.raises(BridgeError, match="isn't one of the user's"):
        live.current(bridge)


def test_league_leaders(fake):
    bridge, answers, requests = fake

    def get(q):
        if "list" not in q:
            return 200, row({"Team.Name": "SC"})
        return 200, {"items": [row({"Player.UniqueId": number, "Player.Name": f"P{number}", "Team.Name": team, "Position": place, "StatValueFloat": value})
                               for number, team, place, value in ((1, "TSG", "1.", 2), (2, "RB", "2.", 1), (3, "SC", "=", 1), (4, "RB", "4.", 0.5))]}

    answers["/get"] = get
    found = league.leaders(bridge, 2)
    assert found["team"] == "SC"
    goals = found["rankings"]["goals"]
    assert [(one["rank"], one["name"], one["value"]) for one in goals["best"]] == [(1, "P1", 2), (2, "P2", 1)]
    assert [(one["rank"], one["name"]) for one in goals["own"]] == [(2, "P3")]
    assert goals["listed"] == 4
    assert league.leaders(bridge, 2, ["assists"])["rankings"].keys() == {"assists"}
    assert all("ref" not in query for _, query in requests)
