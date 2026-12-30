"""Runs the tools against a stand-in for the bridge that answers in the plugin's JSON format. The game isn't involved."""

import asyncio

import pytest
from mcp import Client

from cotrainer import PLUGIN_VERSION, __version__, coaching, condition, game, history, lineup, matches, staff, tactics, training, values
from cotrainer.bridge import Bridge, BridgeError
from cotrainer.server import create_server
from conftest import row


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
    assert (result["cotrainer"], result["bridge_needed"]) == (__version__, PLUGIN_VERSION)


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
        bridge.get("/get", [("props", "Name")])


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
            result = await client.call_tool("fm_get_managed_squad", {})
            return tools, result

    tools, result = asyncio.run(run())
    assert tools == {
        "fm_status", "fm_get_managed_squad", "fm_get_managed_tactics", "fm_get_matches", "fm_get_match",
        "fm_compare_matches", "fm_get_squad_planning", "fm_get_squad_outlook", "fm_check_talents", "fm_plan_rotation", "fm_find_sale_candidates", "fm_get_penalty_takers", "fm_get_squad_contracts",
        "fm_get_players_out_on_loan", "fm_get_player_record", "fm_get_club_finances", "fm_get_transfer_clauses", "fm_get_transfer_offers", "fm_get_board_view",
        "fm_get_club_facilities", "fm_get_league_table", "fm_review_season", "fm_get_rival_squad", "fm_get_upcoming", "fm_get_unread_messages",
        "fm_get_managed_training", "fm_suggest_training_plan", "fm_suggest_styles", "fm_get_squad_condition", "fm_get_player_development",
        "fm_get_player_happiness", "fm_get_player_changes", "fm_get_club_staff", "fm_get_staff_key_attributes",
        "fm_get_training_stars", "fm_estimate_new_coach", "fm_find_coaches", "fm_suggest_coach_assignments",
        "fm_check_today", "fm_check_workload", "fm_check_patches", "fm_get_search_profiles", "fm_get_rival_player", "fm_get_rival_matches",
        "fm_get_league_performance", "fm_get_cups", "fm_get_competitions", "fm_get_inbox", "fm_get_other_team", "fm_get_season_statistics",
        "fm_get_scouting_results", "fm_get_recruitment_focuses", "fm_recommend_players", "fm_get_opponent_report", "fm_analyse_match", "fm_get_staff_tactical_advice", "fm_suggest_lineup_for_next_match", "fm_get_goal_analysis",
        "fm_get_tactic_effectiveness", "fm_get_team_sheet", "fm_get_player_instructions", "fm_get_current_match", "fm_get_league_leaders", "fm_rate_squad_roles", "fm_compare_scouted_roles", "fm_suggest_mentoring_groups"}
    assert not result.is_error


ENUMS = {
    "FM.UI.InPossessionRole": {"InsideFullBack": 4503599627370496, "CentreBack": 8, "Alias": 8},
    "FM.UI.OutOfPossessionRole": {"OPFullBack": 32},
}


@pytest.mark.parametrize(("mask", "name"), [
    (1, "GK"), (4, "DR"), (2097168, "DC (right)"), (1048592, "DC (left)"), (128, "DM"), (2098176, "MC (right)"),
    (2048, "AMR"), (512, "ML"), (16384, "ST"), (0, None), (None, None), (12, None)])
def test_positions(mask, name):
    assert values.position(mask) == name


def test_roles(fake):
    bridge, answers, _ = fake
    answers["/enums"] = lambda q: (200, {q["types"][0]: ENUMS[q["types"][0]]})
    assert values.role(bridge, 4503599627370496, True) == "InsideFullBack"
    assert values.role(bridge, 8, True) == "CentreBack"
    assert values.role(bridge, 32, False) == "FullBack"
    assert values.role(bridge, 99, True) == "unknown (99)"
    assert values.role(bridge, 0, True) is None


def test_tactic(fake):
    bridge, answers, _ = fake
    answers["/enums"] = lambda q: (200, {q["types"][0]: ENUMS[q["types"][0]]})
    answers["/names"] = lambda q: (200, {"1311996258": "LowerTempo"})

    def get(q):
        phase = "InPossession:true" in q["ctx"]
        if "each" in q:
            slot = {"PlayerFromTeamSelectionIndex.UniqueId": 7, "PlayerFromTeamSelectionIndex.Name": "A",
                    "PositionValue": 4, "RoleValue": 4503599627370496 if phase else 32}
            return 200, {"items": [row(slot)] * 11}
        if q["props"] == ["FormationName"]:
            return 200, row({"FormationName": "433" if phase else "4141"})
        return 200, row({"CurrentTacticSlot": 1, "TacticSlot1Name": "One", "TacticSlot1Valid": True, "TacticSlot2Name": "Two",
                         "TacticSlot2Valid": True, "TacticSlot3Valid": False, "Tempo": 1311996258,
                         "TacticalStyleDropdown": {"PropertyValue": 0, "DisplayValue": "Ballbesitz"}})

    answers["/get"] = get
    tactic = tactics.managed_tactic(bridge)
    assert (tactic["name"], tactic["other_tactics"], tactic["style"]) == ("Two", ["One"], "Ballbesitz")
    assert (tactic["formation_in_possession"], tactic["formation_out_of_possession"]) == ("433", "4141")
    assert tactic["team_instructions"]["tempo"] == "LowerTempo"
    assert len(tactic["lineup"]) == 11
    assert tactic["lineup"][0]["role_in_possession"] == "InsideFullBack"
    assert tactic["lineup"][0]["role_out_of_possession"] == "FullBack"


def season(q):
    """Two friendlies' worth of answers: 0 lost 0:3 away, 1 not played yet."""
    home = "isHomeTeam:true" in q.get("ctx", [])
    if q["props"] == ["Team.UniqueId,Team.Name"]:
        return 200, row({"Team.UniqueId": 916, "Team.Name": "Köln"})
    if q.get("list") == ["Team.FixtureList"]:
        shared = {"AwayTeam.UniqueId": 916, "AwayTeam.Name": "Köln", "HomeTeam.UniqueId": 650, "HomeTeam.Name": "Everton"}
        return 200, {"items": [
            row(shared | {"HasResult": True, "Competition.IsFriendly": True, "HomeScore": "3", "AwayScore": "0",
                          "AwayExpectedGoals": 1.43040931224823}),
            row(shared | {"HasResult": False, "Competition.IsFriendly": False, "HomeScore": "-1", "AwayScore": "-1"})]}
    if q.get("list") == ["Team.FixtureList[0].PlayerMatchStats"]:
        return 200, {"items": [row({"Player": {"index": 5}, "Player.UniqueId": 50, "Player.Name": "Home" if home else "Away"})]}
    if q["props"] == ["Stats"]:
        return 200, row({"Stats": {"TotalShots": 17 if home else 15, "AverageRating": 667, "AverageRatingFloat": 6.670000076}})
    if q["props"] == ["PlayerMatchStats"]:
        return 200, row({"PlayerMatchStats": [
            {"player": {"index": 5}, "DistanceRan": 11.4291, "TotalRating": 6.630000114, "Goals": 0},
            {"player": {"index": 6}, "DistanceRan": 0},
            {"player": {"index": 7}, "DistanceRan": 2.5}]})
    if q["props"] == ["PostMatchAnalysisKeyFindings,PlayerOfTheMatch.Name,PlayerOfTheMatchRating"]:
        return 200, row({"PostMatchAnalysisKeyFindings": [{"AnalysisPointCategory": 7, "AnalysisPointString": "1 von 14 Schüssen saß."}],
                         "PlayerOfTheMatch.Name": "Away", "PlayerOfTheMatchRating": 7.360000133})
    assert q["props"] == ["PastMatchPlayerTacticData"]
    role = 4503599627370496 if "InPossession:true" in q["ctx"] else 32
    return 200, row({"PastMatchPlayerTacticData": [{"PlayerIndex": 5, "Position": 4, "PositionRole": role}]})


def test_matches_from_the_users_side(fake):
    bridge, answers, _ = fake
    answers["/get"] = season
    result = matches.matches(bridge)
    played, upcoming = result["played"][0], result["upcoming"][0]
    assert (played["venue"], played["opponent"], played["goals_for"], played["goals_against"], played["xg_for"]) == (
        "away", "Everton", 0, 3, 1.43)
    assert upcoming["match_index"] == 1
    assert "goals_for" not in upcoming
    assert matches.matches(bridge, include_friendlies=False)["played"] == []


def test_match_in_depth(fake):
    bridge, answers, _ = fake
    answers["/get"] = season
    answers["/enums"] = lambda q: (200, {q["types"][0]: ENUMS[q["types"][0]]})
    result = matches.match(bridge, 0)
    assert result["team_stats"] == {"TotalShots": 15, "AverageRatingFloat": 6.67}
    assert result["opponent_stats"]["TotalShots"] == 17
    assert [player["started"] for player in result["players"]] == [True, False]
    player = result["players"][0]
    assert (player["id"], player["name"], player["rating"], player["distance_km"]) == (50, "Away", 6.63, 11.43)
    assert (player["position_in_possession"], player["role_out_of_possession"]) == ("DR", "FullBack")
    assert result["opponent_players"][0]["name"] == "Home"
    assert "position_in_possession" not in result["opponent_players"][0]
    assert (result["key_findings"], result["player_of_the_match"], result["player_of_the_match_rating"]) == (["1 von 14 Schüssen saß."], "Away", 7.36)


def test_review_of_the_latest_matches(fake):
    bridge, answers, _ = fake
    answers["/get"] = season
    [latest] = matches.review(bridge)["matches"]
    assert (latest["match_index"], latest["key_findings"]) == (0, ["1 von 14 Schüssen saß."])


@pytest.mark.parametrize(("index", "message"), [(1, "hasn't been played"), (2, "no match 2"), (-1, "no match -1")])
def test_match_that_cant_be_read(fake, index, message):
    bridge, answers, _ = fake
    answers["/get"] = season
    with pytest.raises(BridgeError, match=message):
        matches.match(bridge, index)


def test_two_groups_of_matches_compared(monkeypatch):
    def one(index, goals_for, goals_against, xg_for, shots_for, friendly=False):
        sides = {f"{field}_{side}": 10 for field in ("possession", "shots", "shots_on_target") for side in ("for", "against")}
        return sides | {"match_index": index, "date": None, "opponent": "X", "competition": "Y", "friendly": friendly, "goals_for": goals_for,
                        "goals_against": goals_against, "xg_for": xg_for, "xg_against": None, "shots_for": shots_for}

    played = [one(0, 9, 0, 5.0, 20, friendly=True), one(1, 0, 1, 1.0, 10), one(2, 1, 1, 1.0, 10), one(4, 3, 0, 2.0, 5)]
    monkeypatch.setattr(matches, "matches", lambda bridge, include_friendlies: {"played": played})
    result = matches.compare(None, last=1)
    assert [match["match_index"] for match in result["a"]["matches"]] == [1, 2]
    assert (result["a"]["wins"], result["a"]["draws"], result["a"]["losses"], result["a"]["per_match"]["points"]) == (0, 1, 1, 0.5)
    assert (result["b"]["per_match"]["xg_per_shot_for"], result["b"]["per_match"]["goals_minus_xg_for"]) == (0.4, 1.0)
    assert result["change"]["goals_for"] == 2.5
    assert "xg_against" not in result["change"]
    assert matches.compare(None, [0], [4])["change"]["goals_for"] == -6
    # Too few matches for one group leaves it empty instead of failing.
    assert matches.compare(None, last=3)["a"]["count"] == 0
    for groups, message in ((([1], None), "both groups"), (([1], [3]), "index 3")):
        with pytest.raises(BridgeError, match=message):
            matches.compare(None, *groups)


@pytest.mark.parametrize(("raw", "clean"), [
    ("Er ist |b|zufrieden|/b|.", "Er ist zufrieden."), ("<b>Gut</b>", "Gut"), ("–", None), ("", None), (None, None)])
def test_texts_lose_the_games_markup(raw, clean):
    assert values.text(raw) == clean


def test_training(fake):
    bridge, answers, _ = fake
    session = {"calendarevent": 1000, "SessionName": "Pause"}
    week = {"WeekStartDate": "2026-08-17", "Friday": {"Date": "2026-08-21", "Events": [session, session]},
            "Saturday": {"Date": "2026-08-22", "IsCurrentDay": True, "Events": [{"calendarevent": 1001, "SessionName": None}]}}
    prefix = "PlayerTraining."
    player = {"UniqueId": 7, "Name": "A", prefix + "TrainingPosition.Position": 8, prefix + "TrainingRating": 7.099999904632568,
              prefix + "AdditionalFocus.IndividualTrainingTypeRow": {"PropertyValue": 0, "DisplayValue": "–"},
              prefix + "TrainingIntensityOrRest.IndividualTrainingIntensityRow": {"PropertyValue": 1, "DisplayValue": "Normal"}}
    fixture = {"FixtureDate": "2026-08-22", "HasResult": False, "HomeTeam.UniqueId": 1, "HomeTeam.Name": "Gegner",
               "AwayTeam.UniqueId": 916, "Competition.Name": "Pokal"}

    def get(q):
        if q.get("base") == ["TrainingCalendar"]:
            return 200, row({"WeeksOverview": [week], "TrainingScheduleName": "Plan"})
        if q.get("list") == ["Team.TeamTraining.TrainingSquad"]:
            return 200, {"items": [row(player, pending=["PlayerTraining.Workload"])]}
        if q.get("list") == ["Team.FixtureList"]:
            return 200, {"items": [row(fixture)]}
        return 200, row({"Team.UniqueId": 916, "Team.Name": "Köln"})

    answers["/get"] = get
    result = training.managed_training(bridge)
    friday, saturday = result["weeks"][0]["days"]
    assert friday["sessions"] == ["Pause", "Pause"]
    assert result["weeks"][0]["session_counts"] == {"Pause": 2}
    assert saturday["match"] == {"opponent": "Gegner", "venue": "away", "competition": "Pokal"}
    trained = result["players"][0]
    assert (trained["position"], trained["training_rating"], trained["additional_focus"], trained["intensity"]) == (
        "DL", 7.1, None, "Normal")
    assert result["unanswered"] == {"PlayerTraining.Workload": 1}


def test_condition_ignores_placeholders(fake):
    bridge, answers, _ = fake
    healthy = {"UniqueId": 1, "IsInjured": False, "CurrentInjury": {"InjuryReturnDays": 0, "IsActive": False},
               "BansOverview": [{"BanIsActive": False, "Name": "5 Gelbe Karten"}], "PlayerStatusFlagsForTeam": []}
    injured = {"UniqueId": 2, "Condition": -1, "IsInjured": True, "CurrentInjury": {"InjuryReturnDays": 9},
               "BansOverview": [{"BanIsActive": True, "BanScopeString": "Liga", "BanCountRemaining": 1}],
               "PlayerStatusFlagsForTeam": [{"StatusTitleFull": "Verletzt"}]}
    squad_lists(answers, [row(healthy)], [row(healthy), row(injured)])
    first, second = condition.squad_condition(bridge)["players"]
    assert (first["injury"], first["bans"]) == (None, [])
    assert (second["condition"], second["injury"]["shortest_absence_days"]) == (None, 9)
    assert (second["bans"][0]["matches_remaining"], second["status"][0]["title"]) == (1, "Verletzt")


def test_development_and_happiness(fake):
    bridge, answers, _ = fake

    def attribute(name, low, high):
        return {"AttributeTypeInfo": {"Name": name},
                "AttributeValues": {"AttributeMinValue": low, "AttributeMaxValue": high, "AttributeImprovementLevel": 1}}

    player = {"UniqueId": 7, "Name": "A", "AttributesTechnical": [attribute("Abschluss", 14, 14), attribute("Pass", 9, 12)],
              "PlayerTraining.ProgressReport.ProgressionSummary": "|b|Besser|/b|",
              "HappinessNegatives": [{"Name": "Gegen den Trainer"}], "HappinessClub": {"ProsList": ["–"], "Description": "Gut"}}

    def get(q):
        if "list" in q:
            return 200, {"items": []}
        # The first list doesn't hold the player: only the second does.
        return (200, row(player)) if q["base"] == ["Team.FilteredPlayers[UniqueId=7]"] else (404, "No such item")

    answers["/get"] = get
    result = condition.player_development(bridge, 7)
    assert [item["value"] for item in result["attributes"]["technical"]] == [14, "9-12"]
    assert result["summary"] == "Besser"
    happiness = condition.player_happiness(bridge, 7)
    assert happiness["negatives"] == ["Gegen den Trainer"]
    assert happiness["areas"]["club"] == {"summary": "Gut", "pros": [], "cons": []}
    with pytest.raises(BridgeError, match="No player 8 in the squad"):
        condition.player_happiness(bridge, 8)


def test_player_on_loan_shows_no_stand_ins(fake):
    bridge, answers, _ = fake
    role = "PlayerTraining.OOPTraining.IndividualOOPTrainingRoleRow"
    left_open = ["PlayerTraining.TrainingPosition.Position"]
    away = {"UniqueId": 7, "PlayerTraining.TrainingPosition": None, role: {"PropertyValue": 0, "DisplayValue": "Flügelspieler"},
            "CanViewPlayingTimeInfo": False, "ExpectedVsPromisedPlayingTimeText": "Unterschreitet",
            "HappinessTraining": {"Severity": -111, "Description": "-"}}
    answers["/get"] = lambda q: (200, {"items": []} if "list" in q else row(away, pending=left_open))
    development = condition.player_development(bridge, 7)
    assert development["training"] is None
    assert "unanswered" not in development
    happiness = condition.player_happiness(bridge, 7)
    assert happiness["playing_time"] is None
    assert not {"training", "playing_time"} & happiness["areas"].keys()


def test_goalkeepers_get_their_own_attributes(fake):
    bridge, answers, _ = fake
    keeper = {"UniqueId": 1, "PlayerTraining.ProgressReport.IsGoalkeeper": True, "AttributesGoalkeeping": [
        {"AttributeTypeInfo": {"Name": "Reflexe"}, "AttributeValues": {"AttributeMinValue": 17, "AttributeMaxValue": 17}}]}
    answers["/get"] = lambda q: (200, {"items": [row(keeper)]} if "list" in q else row(keeper))
    assert condition.player_development(bridge, 1)["attributes"]["goalkeeping"][0]["value"] == 17


@pytest.mark.parametrize("params", [
    [("list", "HumanPersonSearch.PersonList"), ("props", "Name")],
    [("list", "HumanPersonSearch.PersonList"), ("props", "Name"), ("ctx", "Type:0")],
    [("base", "HumanPersonSearch"), ("props", "PlayerInterestTypeString"), ("ctx", "Type:2")],
    [("list", "HumanPersonSearch.PersonList"), ("props", "Name"), ("ctx", "Type:2"), ("ctx", "Type:1")],
    [("props", "Name,HumanPersonSearch.PersonListCount")],
    [("list", "Team.NextFixture.HomeTeam.StaffAllList"), ("props", "Name")],
    [("list", "Team.StaffAllList"), ("props", "Name"), ("ref", "team:Team.NextFixture.HomeTeam")],
    [("list", "Team.Players"), ("props", "Name"), ("ctx", "Type:1")],
    [("list", "Team.Players"), ("props", "Name"), ("itemAs", "Person")],
    [("base", "Team.Tactic"), ("props", "Tempo"), ("each", "InstructionID:0:99")],
])
def test_only_checked_reads_reach_the_game(fake, params):
    bridge, _, requests = fake
    with pytest.raises(BridgeError, match="checked reads"):
        bridge.get("/get", [("root", "Human"), *params])
    assert requests == []


def test_another_clubs_team_is_refused(fake):
    bridge, answers, requests = fake
    answers["own"] = {"Club.Name": "1. FC Köln", "Team.Name": "VfL Osnabrück"}
    with pytest.raises(BridgeError, match="VfL Osnabrück as the manager's team"):
        game.squad(bridge)
    assert requests == []
    answers["own"]["Team.Name"] = "1. FC Köln II"
    squad_lists(answers, [])
    assert game.squad(bridge)["count"] == 0


def test_staff(fake):
    bridge, answers, _ = fake
    coach = {"UniqueId": 1, "Name": "Greiber", "CoachingBadges": {"CoachingBadgeString": "Pro-Lizenz"},
             "FullContract.Wage": {"DisplayValue": "2,9K €/W.", "SortValue": 2471},
             "GoalkeepingCoachingAttribute": {"Name": "Torhüter", "PropertyValue": 14, "DisplayString": "Gut"},
             "NegotiatingAttribute": {"PropertyValue": 0}}

    def get(q):
        if "list" in q:
            return 200, {"items": [row(coach), row({"UniqueId": 2, "JobString": "Trainer / Spieler"})]}
        return 200, row({"StaffMedicalSubGroup.Count": 11, "StaffMedicalSubGroup.MaxValue": 12,
                         "StaffMedicalSubGroup.LongString": "1 unbesetzte Stelle"})

    answers["/get"] = get
    result = staff.club_staff(bridge)
    assert result["departments"]["medical"] == {"count": 11, "allowed": 12, "vacancies": "1 unbesetzte Stelle"}
    assert result["count"] == 2
    person = result["staff"][0]
    assert person["attributes"]["negotiating"] is None
    assert (person["levels"]["negotiating"], person["levels"]["goalkeeping"]) == (None, "good")
    assert (person["badges"], person["wage"], person["attributes"]["goalkeeping"]) == ("Pro-Lizenz", "2,9K €/W.", 14)


def test_levels_have_the_games_limits():
    assert [staff.level(value) for value in (1, 3, 4, 6, 7, 9, 10, 11, 12, 14, 15, 17, 18, 19, 20)] == [
        "unsuited", "unsuited", "poor", "poor", "fair", "fair", "average", "average", "good", "good",
        "very_good", "very_good", "outstanding", "outstanding", "elite"]


def test_suitability(fake):
    bridge, answers, requests = fake
    inside_back, full_back = 4503599627370496, 32

    def get(q):
        in_possession = "InPossession:true" in q.get("ctx", [])
        if "each" in q:
            # DC (left): the role table is asked for DC alone.
            return 200, {"items": [row({"PositionValue": 1048592, "RoleValue": inside_back if in_possession else full_back})] * 11}
        if q["props"] == ["FormationName"]:
            return 200, row({"FormationName": "433"})
        if "PositionalAbilitiesRoleTable" not in q["props"][0]:
            return 200, {"items": [row({"UniqueId": 1}), row({"UniqueId": 2})]}
        assert "PositionMask:u:16" in q["ctx"]
        table = [{"TacticsRoleID": inside_back, "CurrentAbilityStars": {"MinValue": 17, "MaxValue": 18}},
                 {"TacticsRoleID": full_back, "CurrentAbilityStars": {"MinValue": -1, "MaxValue": -1}}]
        return 200, {"items": [row({"UniqueId": 1, "PositionalAbilitiesRoleTable": table}),
                               row({"UniqueId": 2, "PositionalAbilitiesRoleTable": [
                                   {"TacticsRoleID": full_back, "CurrentAbilityStars": {"MinValue": 7, "MaxValue": 7}}]})]}

    answers["/get"] = get
    slots = lineup.suitability(bridge)["slots"]
    assert len(slots) == 11
    assert slots[0]["players"] == [
        {"id": 1, "stars_in_possession": [3.5, 4.0], "stars_out_of_possession": None},
        {"id": 2, "stars_in_possession": None, "stars_out_of_possession": [0.0, 0.0]}]
    # One position in two phases, from two squad lists each; the phase with a missing rating is asked twice.
    assert sum("RoleTable" in q["props"][0] for _, q in requests) == 6


def test_key_attributes(fake):
    bridge, answers, _ = fake

    def get(q):
        if q["props"] == ["ContextJob"]:
            return 200, {"items": [row({"ContextJob": {"JobType": 34, "JobString": name}}) for name in ("U19-Torwarttrainer", "Torwarttrainer")]}
        if "ctx" not in q:
            return 200, {"items": [row({"GoalkeepingCoachingAttribute": {"Name": "Torhüter", "PropertyValue": n}}) for n in (0, 1)]}
        # The first one has no value there, so the second has to be asked.
        assert q["skip"] == ["1"]
        category = 2 if q["ctx"] == ["JobType:34"] else 0
        attribute = {"Name": "Torhüter", "AttributeHighlightCategory": category}
        return 200, {"items": [row({"AttributesCoaching": [attribute]})]}

    answers["/get"] = get
    result = staff.key_attributes(bridge)
    jobs = {job["job"]: job["attributes"] for job in result["jobs"]}
    assert result["source"] == "game"
    assert jobs["Torwarttrainer"] == ["goalkeeping"]
    assert jobs["Scout"] == []


def test_history_compares_game_dates(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path / "data"))
    bridge, answers, _ = fake
    now = {"date": "2026-08-22", "finishing": 8}

    def get(q):
        if q["root"] == ["game"]:
            return 200, row({"CurrentGameDate": now["date"]})
        if "list" not in q:
            return 200, row({"Name": "H D", "Club.Name": "1. FC Köln", "Team.Name": "1. FC Köln"})
        values = {"AttributeMinValue": now["finishing"], "AttributeMaxValue": now["finishing"]}
        return 200, {"items": [row({"UniqueId": 7, "AttributesTechnical": [
            {"AttributeTypeInfo": {"Name": "Abschluss"}, "AttributeValues": values}],
            "AttributesGoalkeeping": [{"AttributeTypeInfo": {"Name": "Abschluss"}, "AttributeValues": values}]})]}

    answers["/status"] = lambda q: (200, {})
    answers["/get"] = get
    assert history.player_changes(bridge, 7) == {"since": None, "changes": []}
    history.record(bridge)
    history.record(bridge)
    assert history.player_changes(bridge, 7) == {"since": "2026-08-22", "changes": []}
    now.update(date="2026-09-20", finishing=9)
    history.record(bridge)
    assert history.player_changes(bridge, 7)["changes"] == [
        {"attribute": "Abschluss", "group": "technical", "from": 8, "to": 9, "date": "2026-09-20"}]
    # Back in the older save, the change lies in the future.
    now.update(date="2026-08-22", finishing=8)
    assert history.player_changes(bridge, 7)["changes"] == []


def coaches(q):
    """Reutershahn and a weaker colleague attack; nobody else coaches."""
    if "list" not in q:
        return 200, row({"CoachWorkload.AttackingTacticalCategory": 1})

    def coach(number, stars):
        return row({"Coach.UniqueId": number, "Coach.Name": str(number), "AttackingTacticalCategory.IsAssigned": True,
                    "AttackingTacticalCategory.StarRange": {"MinValue": stars, "MaxValue": stars},
                    "FitnessCategory.IsAssigned": False, "FitnessCategory.StarRange": {"MinValue": 0, "MaxValue": 0}})
    return 200, {"items": [coach(1, 18), coach(2, 16)]}


NEW_COACH = {"attacking": 15, "tactical": 16, "technical": 17, "defending": 17, "possession": 15, "goalkeeping": 1, "fitness": 12,
             "set_pieces": 8, "tactical_knowledge": 17, "determination": 18, "authority": 17, "motivating": 20}


def test_training_stars_follow_the_best_coach(fake):
    bridge, answers, _ = fake
    answers["/get"] = coaches
    areas = {area["category"]: area for area in coaching.training_stars(bridge)["areas"]}
    assert (areas["attacking_tactical"]["stars"], areas["attacking_tactical"]["workload"]) == (4.0, "low")
    assert (areas["fitness"]["stars"], areas["fitness"]["coaches"]) == (None, [])


def test_new_coach(fake):
    bridge, answers, _ = fake
    answers["/get"] = coaches
    result = coaching.with_new_coach(bridge, NEW_COACH, ["attacking_tactical"], leaving=1)
    area = result["areas"][0]
    assert result["estimate"] is True
    assert (area["stars_before"], area["stars"], area["workload"]) == (4.0, 4.5, "low")
    # A second area costs a star in both, so the coach who stays isn't beaten by much.
    split = coaching.with_new_coach(bridge, NEW_COACH, ["attacking_tactical", "fitness"])["areas"]
    assert (split[0]["stars"], split[7]["stars"], split[7]["workload"]) == (4.0, 3.0, "normal")
    with pytest.raises(BridgeError, match="needed as numbers.*motivating"):
        coaching.with_new_coach(bridge, {**NEW_COACH, "motivating": None})
    with pytest.raises(BridgeError, match="Unknown area"):
        coaching.with_new_coach(bridge, NEW_COACH, ["finishing"])
    with pytest.raises(BridgeError, match="Nobody with the id 9"):
        coaching.with_new_coach(bridge, NEW_COACH, leaving=9)


def test_staff_search_waits_until_it_is_filled(fake, monkeypatch):
    bridge, answers, _ = fake
    waits = []
    monkeypatch.setattr(staff.time, "sleep", waits.append)
    everyone = [row({"UniqueId": number}) for number in range(450)]
    totals = iter([100, 100, 250])

    def get(q):
        listed = everyone[:next(totals, 450)]
        return 200, {"total": len(listed), "items": listed[int(q["skip"][0]):][:200]}

    answers["/get"] = get
    assert staff.search_staff(bridge)["count"] == 450
    assert len(waits) == 4
    totals = iter([100] * 50)
    with pytest.raises(BridgeError, match="isn't complete yet, it lists 100"):
        staff.search_staff(bridge)


def test_coaches_of_other_clubs(fake, monkeypatch):
    monkeypatch.setattr(staff.time, "sleep", lambda _: None)
    bridge, answers, _ = fake
    strong = {f"{staff.ATTRIBUTES[name]}Attribute": {"PropertyValue": value} for name, value in NEW_COACH.items()}
    clubs = {0: [row({"UniqueId": 1, "Name": "Own"})], 1: [row({"UniqueId": 8, "Name": "Good", **strong}), row({"UniqueId": 9, "Name": "President"}),
                 row({"UniqueId": 10, "ContextJob": {"JobType": 16}, **strong})]}

    nobody = {"$type": "SI.Bindable.NullReference"}
    free = row({"UniqueId": 20, "Name": "Free", "ContextJob": {"JobType": 16, "Team": nobody}, **strong}, pending=["Club.Name"])
    found = [free, clubs[0][0], *(row({"UniqueId": 1000 + number}) for number in range(300))]

    def get(q):
        place = q.get("list", [""])[0]
        if q["props"] == ["Team.UniqueId"]:
            return 200, row({"Team.UniqueId": 100})
        if place == "Team.Division.TeamList":
            return 200, {"items": [row({"UniqueId": number, "CanViewStaffList": number != 102}) for number in (100, 101, 102)]}
        if place == "Team.StaffAllList":
            return 200, {"items": clubs[0]}
        if place == "HumanPersonSearch.PersonList":
            assert q["ctx"] == ["Type:2"]
            page = found[int(q["skip"][0]):][:200]
            return 200, {"total": len(found), "items": page}
        if place.startswith("Team.Division"):
            return 200, {"items": clubs[int(place.split("[")[1][0])]}
        return coaches(q)

    answers["/get"] = get
    assert [person["id"] for person in staff.division_staff(bridge)["staff"]] == [8, 9, 10]
    result = coaching.candidates(bridge, "attacking_tactical")
    assert (result["stars_now"], result["target"], result["reaching"]) == (4.0, 4.5, 2)
    assert result["needed"][:2] == ["attacking", "determination"]
    assert set(result["candidates"][0]["levels"]) == set(result["needed"])
    assert [(one["id"], one["stars"]) for one in result["candidates"]] == [(20, 4.5), (8, 4.5)]
    assert [one["free"] for one in result["candidates"]] == [True, None]
    assert result["looked_at"] == {"staff_search": 302, "division": 3}
    assert coaching.candidates(bridge, "attacking_tactical", 4.5)["reaching"] == 2
    # Nobody gets there: the best there are, said plainly.
    missed = coaching.candidates(bridge, "attacking_tactical", 5)
    assert (missed["reaching"], [one["id"] for one in missed["candidates"]]) == (0, [20, 8])
    assert staff.person(bridge, 1)["name"] == "Own"
    with pytest.raises(BridgeError, match="Nobody with the id 7"):
        staff.person(bridge, 7)


def test_best_assignment(fake):
    bridge, answers, _ = fake
    strong = {f"{staff.ATTRIBUTES[name]}Attribute": {"PropertyValue": value} for name, value in NEW_COACH.items()}
    weak = {name: {"PropertyValue": 5} for name in strong}

    def get(q):
        if q.get("list") == ["Team.StaffAllList"]:
            return 200, {"items": [row({"UniqueId": 1, **strong}), row({"UniqueId": 2, **weak})]}
        if "list" not in q:
            return 200, row({"CoachWorkload.AttackingTacticalCategory": 1})
        # Both attack; the strong one could defend as well, the weak one can't do anything else.
        return 200, {"items": [
            row({"Coach.UniqueId": number, "Coach.Name": str(number), "AttackingTacticalCategory.IsAssigned": True,
                 "AttackingTacticalCategory.CanEdit": True, "DefendingTacticalCategory.CanEdit": number == 1,
                 "AttackingTacticalCategory.StarRange": {"MaxValue": stars}}) for number, stars in ((1, 17), (2, 14))]}

    answers["/get"] = get
    result = coaching.best_assignment(bridge)
    assert result["changes"] == [{"id": 1, "name": "1", "from": ["attacking_tactical"], "to": ["defending_tactical"]}]
    areas = {area["category"]: area for area in result["areas"]}
    assert (areas["attacking_tactical"]["stars_before"], areas["attacking_tactical"]["stars"]) == (3.5, 2.0)
    assert (areas["defending_tactical"]["stars_before"], areas["defending_tactical"]["stars"]) == (None, 4.5)


def test_the_assistant_learns_why_the_game_does_not_answer():
    async def ask():
        async with Client(create_server(Bridge("http://localhost:1"))) as client:
            return await client.call_tool("fm_status", {})

    result = asyncio.run(ask())
    assert result.is_error
    assert "Is Football Manager 27 running" in result.content[0].text


TRIAL = {"StatusFlag": -1, "IneligibilityReason": 24, "StatusReason": "Probespieler sind für diesen Wettbewerb nicht spielberechtigt"}
NO_CONTRACT = {"StatusFlag": 75, "IneligibilityReason": 0, "StatusReason": "Ablösefrei verfügbar"}
AWAY = {"StatusFlag": -1, "IneligibilityReason": 5, "StatusReason": "Auf Länderspielreise mit Südafrika U23. Erwartetes Rückkehrdatum: 26.10.2026"}


@pytest.mark.parametrize("flags, trialist, not_eligible, away_until", [
    (None, False, None, None), ([{"StatusFlag": 86, "IneligibilityReason": 0}], False, None, None), ([TRIAL, NO_CONTRACT], True, "trial", None),
    ([NO_CONTRACT], True, None, None), ([AWAY], False, "international", "2026-10-26"), ([{"IneligibilityReason": 5, "StatusReason": None}], False, "international", None),
    ([{"IneligibilityReason": 1}], False, "banned", None), ([{"IneligibilityReason": 99}], False, "ineligible", None)])
def test_who_may_not_play(flags, trialist, not_eligible, away_until):
    assert game.eligibility(flags) == {"trialist": trialist, "not_eligible": not_eligible, "away_until": away_until}


def test_squad_and_condition_name_the_trialist(fake):
    bridge, answers, _ = fake
    squad_lists(answers, [row({"UniqueId": 1, "PlayerStatusFlagsForTeam": [TRIAL]})], [])
    for found in (game.squad(bridge), condition.squad_condition(bridge)):
        assert (found["players"][0]["trialist"], found["players"][0]["not_eligible"]) == (True, "trial")
    assert "flags" not in game.squad(bridge)["players"][0]
