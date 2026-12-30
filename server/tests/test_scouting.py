"""Scouting, recommendations, opponent, tactic effectiveness and the rest against answers in the shape the game gave on 2026-12-22."""

import json

import pytest

from cotrainer import club, condition, league, opponent, player, profile, scouting, tactics
from cotrainer.bridge import BridgeError
from cotrainer.values import positions

STARS = {"MinValue": 16, "MaxValue": 16, "IsScoutsOpinion": False}


def attributes(**values):
    return [{"AttributeValues": {"AttributeMinValue": low, "AttributeMaxValue": high}, "AttributeTypeInfo": {"ID": number, "Name": name}}
            for name, (number, low, high) in values.items()]


def percent(value):
    return {"HasRecentChange": False, "MaxValue": value, "MinValue": value, "RecentChange": 0, "UsesRange": False}


ADVICE = {"AdviceUiLink": 0, "IsPro": True, "Text": "Derzeit kein nennenswertes Feedback", "Type": 0}
FORMATIONS = {"FormationsUsed": {"InPossessionFormations": [
    {"ChancesCreated": 7, "FormationChancesFrequency": 53, "FormationType": "4-3-3 DM Breit", "FormationUsedMinutes": 371, "FormationUsedPercentage": 100}]}}
SCOUTED = {
    "UniqueId": 42, "Name": "Gandelman", "Age": 26, "PositionCombinedString": "M/OM (Z)", "Club.Name": "Lecce", "FullContract.EndDate": "2029-06-30",
    "TransferValueRange": {"TransferValueRangeMaxValue": 2803453, "TransferValueRangeString": "3,3Mio. €"},
    "ScoutRecommendation": "Wäre eine sehr gute Verpflichtung.", "ScoutCurrentAbilityStarRange": STARS,
    "ScoutPotentialAbilityStarRange": {"MinValue": 16, "MaxValue": 17}, "ScoutedBestPosition": 1024, "ScoutedBestRole": 32,
    "DaysSinceLastScouted": {"SortValue": 4, "DisplayValue": "4"}, "ScoutedMinWage": {"DisplayValue": "12,95K €/W."},
    "PlayerReportForContextTeam.ScoutedProConsList": {"ProsList": [{"ProConsLongString": "Bringt es auf eine beeindruckende Sprunghöhe."}]},
    "PlayerReportForContextTeam.ScoutedTransferInfo": {"ExpectedTransferInterest": {"ShortString": "Interessiert"}},
    "AttributesTechnical": attributes(Passen=(18, 14, 14), Technik=(22, 9, 12)),
    "PositionalAbilitiesRoleTable": [{"TacticsRoleID": 7, "CurrentAbilityStars": STARS}]}
RIVAL = {k: v for k, v in SCOUTED.items() if k != "Club.Name"} | {"UniqueId": 77, "Name": "Kemlein", "PositionCombinedString": "DM, M (Z)"}
TRAINING = "PlayerTraining.AdditionalFocus."
FOCUS = {"Name": "Passspiel", "Recommended": True, "IsActive": True, "ImportantAttributes": [{"Name": "Passen", "PropertyValue": 14}]}
OWN = {
    "UniqueId": 1, "Name": "Holder", "AttributesTechnical": attributes(Passen=(18, 13, 13), Technik=(22, 11, 11)),
    "PositionalAbilitiesRoleTable": [{"TacticsRoleID": 7, "CurrentAbilityStars": {"MinValue": 15, "MaxValue": 15}}],
    "Footedness.LeftFootedness": 7, "Footedness.LeftFootednessString": "Schwach", "Footedness.RightFootedness": 20,
    "Footedness.RightFootednessString": "Sehr stark", "CanViewPlayerTraits": True, "PlayerTraits": [{"Name": "Versucht lange Pässe"}],
    "CoachCurrentAbilityStarRange": STARS, "CoachPotentialAbilityStarRange": STARS, "GoalkeepingRating": 1, "CanViewPositionalAbilities": True,
    "PositionalAbilities": [{"DisplayValue": "TW", "PropertyValue": 1}, {"DisplayValue": "M (Z)", "PropertyValue": 20}],
    "PlayerTraining.TrainingPosition": {}, "PlayerTraining.TrainingPosition.TargetRole.TacticsRoleID": 7,
    f"{TRAINING}IndividualTrainingType": FOCUS,
    f"{TRAINING}PossibleIndividualTrainingTypes": [{"Name": "–", "IsActive": False, "ImportantAttributes": []}, FOCUS],
    "Appearances": 2, "Minutes": {"PropertyValue": 180, "Count": 2}}


def fixture(home, away, competition, score):
    return {"FixtureDate": "2026-08-29", "Competition.Name": competition, "HasResult": score is not None, "HomeTeam.Name": home, "AwayTeam.Name": away,
            "HomeScore": score and score[0], "AwayScore": score and score[1], "HomeExpectedGoals": 1.5, "AwayExpectedGoals": 0.5}


ONES = {
    None: {"Team.Name": "1. FC Köln", "Club.Name": "1. FC Köln", "Team.UniqueId": 916, "HumanScoutedPlayersCount": 474, "CurrentGameDate": "2026-08-22"},
    "ScoutingCentreActions.ScoutingCentreCounts": {"RecommendedPlayerCount": 17},
    "Club": {"TransferBudget": 293537},
    "Team.Division": {"Name": "Bundesliga"},
    "Team.NextFixture": {"HomeTeam.Name": "Osnabrück", "AwayTeam.Name": "1. FC Köln"},
    "Team.NextFixture.HomeTeam": {
        "Name": "Osnabrück", "ScoutReportStrengths": [{"ProConsLongString": "Stark bei Ecken."}], "ExpectedFormations": FORMATIONS,
        "TeamReportExpectedTactic": {"FormationType": "5-2-2-1 DM OM", "IsValid": True}, "ExpectedTacticalStyle": {"TacticalStyleName": "Flügelspiel"}},
    "Team": {
        "GoalAnalysisScoring": {
            "GoalTimes": {"OneToFifteenMinutes": {"DisplayValue": 2, "PropertyValue": 40}, "NinetyPlusMinutes": {"DisplayValue": 0}},
            "ShotLocationPitch": {"LocationSixYardBox": {"SubjectStatValue": 1}, "LocationOutsideBoxWideLeft": {"SubjectStatValue": 0}},
            "ShotTypeList": [{"DisplayValue": "Platzierter Schuss", "PropertyValue": 8}, {"DisplayValue": "Kopfball", "PropertyValue": 0}]},
        "AssistAnalysisScoring": {"AssistLocations": {"AssistLocationOwnHalf": 1}, "SummaryStrings": ["9 von 14"]}, "ExpectedFormations": FORMATIONS},
    "Team.Tactic": {
        "CurrentTacticSlot": 0, "TopThreeRecommendedTacticalStyles": [3, 4], "TacticSlot1Name": "4-3-3", "FormationName": "4-3-3",
        "TacticalEffectivenessForTacticSlot.OverallEffectiveness": percent(58),
        "TacticalEffectivenessForTacticSlot.PlayerAbility": {
            "AdviceForComponent": ADVICE, "CapabilityScore": percent(62), "CapabilityKeyFactor": {"Type": 1}, "Scout": {"$ref": "Person"}},
        "TacticalEffectivenessForTacticSlot.PlayerBuyIn": {"AdviceForComponent": ADVICE | {"Type": 3, "Text": "Gut"}},
        "TacticalEffectivenessForTacticSlot.TacticalUnderstanding": {"PassingStyle": {"MatchExposure": percent(34)}}},
    "Team.CurrentComps[1].Stage": {"StageName": "1. Runde", "IsCupStage": True},
}
LISTS = {
    # Someone on loan at the user's club is on the scouts' list too.
    "ScoutingCentreActions.Players": [SCOUTED, SCOUTED | {"UniqueId": 77, "Name": "Moerstedt", "Club.Name": "1. FC Köln"}],
    "ScoutingInfo.RecruitmentFocusesList": [{"Name": "Mitteleuropa", "RecommendedPlayerPoolCount": 1, "MinAgeValue": {"DisplayValue": "15"}}],
    "ScoutingInfo.RecruitmentFocusesList[0].RecommendedPlayerPool": [{"UniqueId": 5, "Name": "Khudyakov"}],
    "Club.Scouts": [{"UniqueId": 9, "Name": "Costa", "JobString": "Scout"}],
    "Club.Teams": [{"Name": "1. FC Köln"}, {"Name": "1. FC Köln U19"}],
    "Club.Teams[1].Players": [{"Name": "Reiners", "AverageRating": 0}],
    "Team.Players": [OWN], "Team.FilteredPlayers": [],
    "Team.Division.TeamList": [{"UniqueId": 916, "Name": "1. FC Köln"}, {"UniqueId": 1, "Name": "Union Berlin"}],
    "Team.Division.TeamList[1].Players": [RIVAL],
    "Team.Division.TeamList[0].FixtureList": [],
    "Team.Division.TeamList[1].FixtureList": [
        fixture("FC Baden", "Union Berlin", "Testspiel", ("0", "4")), fixture("Bayern", "Union Berlin", "Bundesliga", ("2", "1")),
        fixture("Union Berlin", "Bayern", "Bundesliga", None)],
    "Team.CurrentComps": [{"Name": "Bundesliga"}, {"Name": "DFB-Pokal"}],
    "Team.CurrentComps[1].CurrentStages": [{"StageName": "1. Runde"}],
    "Team.CurrentComps[1].Stage.CupTies": [{"HomeTeam.Team.Name": "Düsseldorf", "AwayTeam.Team.Name": "Union Berlin", "HomeScore": None}],
    "Club.Nation.Continent.PlayableNations": [{"Name": "Deutschland"}],
    "Club.Nation.Continent.PlayableNations[0].PlayableLeagues": [{"Name": "Bundesliga"}],
    "HumanPortalFilteredMessages": [{"NewsTitleString": "Fitnesstests", "NewsItemHasBeenRead": True}],
}
PLACE = {"id": 1, "name": "Holder", "position_in_possession": "MC (left)", "role_in_possession": "X",
         "position_out_of_possession": "MC", "role_out_of_possession": "Y"}


@pytest.fixture
def career(fake, monkeypatch, tmp_path):
    bridge, answers, requests = fake
    slot = {"PlayerFromTeamSelectionIndex.UniqueId": 1, "PlayerFromTeamSelectionIndex.Name": "Holder", "PositionValue": 1024, "RoleValue": 7}

    def get(q):
        if q.get("each") == ["TeamSelectionIndex:11:20"]:
            return 200, {"items": [{"source": {}, "values": {}, "pending": ["x"]}, {"source": {}, "values": slot}]}
        if q.get("each") == ["PlayerInstructionGroupID:0:16"]:
            # Group 8 with the ball is set by the user, group 11 without it by the role.
            chosen = {8: (3, False)} if "InPossession:true" in q["ctx"] else {8: (3, False), 11: (29, True)}
            return 200, {"items": [
                {"source": {}, "values": dict(zip(("SelectedPlayerInstruction", "PlayerInstructionGroupIsLocked"), chosen.get(group, (0, False)), strict=True))}
                for group in range(17)]}
        if "each" in q:
            return 200, {"items": [{"source": {}, "values": slot}]}
        if "list" in q:
            return 200, {"items": [{"source": {}, "values": values} for values in LISTS[q["list"][0]]]}
        base = q.get("base", [None])[0]
        return 200, {"values": OWN if base and base.startswith("Team.Players[") else ONES[base]}

    answers["/get"] = get
    enums = {
        "FM.UI.PlayerInstruction": {"PI_NONE": 0, "PI_TAKE_MORE_RISKS": 3, "PI_HIGHER_PRESSING_INTENSITY": 29},
        "FM.UI.PlayerInstructionGrouping": {"Invalid": -1, "PassingRisk": 8, "TriggerPress": 11, "Marking": 12},
        "FM.UI.TacticalStyles": {"Invalid": -1, "VerticalTikiTaka": 3, "WingPlay": 4}}
    answers["/enums"] = lambda q: (200, {q["types"][0]: enums.get(q["types"][0], {"BoxToBox": 32})})
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    roles = {"in_possession": {"X": {"key": [18, 22], "useful": []}}, "out_of_possession": {"Y": {"key": [18], "useful": []}}}
    (tmp_path / profile.ROLES_FILE).write_text(json.dumps(roles), encoding="utf-8")
    monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": [PLACE]})
    return bridge, requests


def test_scouting_results(career):
    bridge, _ = career
    result = scouting.found(bridge)
    one, = result["players"]
    assert (result["scouted_players"], result["recommended"]) == (474, 17)
    assert (one["stars"], one["potential_stars"], one["best_position"], one["best_role_in_possession"]) == (3, 3.25, "MC", "BoxToBox")
    assert (one["interest"]["in_a_transfer"], one["days_since_scouted"], one["wage_demand"]) == ("Interessiert", "4", ["12,95K €/W.", None])
    assert one["report"]["pros"] == ["Bringt es auf eine beeindruckende Sprunghöhe."]
    focus, = scouting.focuses(bridge)["focuses"]
    assert (focus["recommended"], focus["ages"]) == ([{"id": 5, "name": "Khudyakov"}], ["15", None])


def test_recommendations(career):
    bridge, requests = career
    place, = scouting.recommendations(bridge)["places"]
    scouted, = place["from_scouts"]
    assert (place["holder_stars"], scouted["stars_here"], scouted["name"]) == (2.5, 3, "Gandelman")
    # The scouts give 9 to 12 for technique: its middle is below the 11 of the user's own player.
    assert (scouted["key_attributes_met"], scouted["key_attributes"], scouted["below"]) == (1, 2, ["Technik"])
    assert scouted["within_transfer_budget"] is False
    # Two of two key attributes are asked of players without stars for the role.
    assert place["from_league"] == []
    # Another club's team must never be passed to the game as the team in question.
    assert {ref for _, query in requests for ref in query.get("ref", [])} <= {"Judge:Team.Manager", "team:Team"}
    assert scouting.recommendations(bridge, "gk")["places"] == []


def test_recommendations_from_the_league(career, monkeypatch):
    monkeypatch.setitem(LISTS, "Team.Division.TeamList[1].Players", [RIVAL | {"AttributesTechnical": attributes(Passen=(18, 14, 14), Technik=(22, 12, 12))}])
    found, = scouting.recommendations(career[0], "mc")["places"][0]["from_league"]
    assert (found["name"], found["club"], found["key_attributes_met"]) == ("Kemlein", "Union Berlin", 2)
    assert "attributes" not in found


def test_what_the_scouts_say_about_signing(career, monkeypatch):
    cons = {"PlayerReportForContextTeam.ScoutedProConsList": {"ConsList": [{"ProConsLongString": "Relativ verletzungsanfällig."}, {}]}}
    monkeypatch.setitem(LISTS, "ScoutingCentreActions.Players", [SCOUTED | cons, {"UniqueId": 43}])
    terms = scouting.reported_terms(career[0])
    assert terms[42] == {
        "wage_demand": ["12,95K €/W.", None], "interest": {"in_a_transfer": "Interessiert", "in_a_loan": None}, "cons": ["Relativ verletzungsanfällig."]}
    assert terms[43]["cons"] == [] and terms[43]["wage_demand"] == [None, None]


def test_nations_of_scouted_and_league_players(career, monkeypatch):
    monkeypatch.setitem(LISTS, "ScoutingCentreActions.Players", [SCOUTED | {"Nation.Name": "Israel"}])
    monkeypatch.setitem(LISTS, "Team.Division.TeamList[1].Players", [RIVAL | {"Nation.Name": "Deutschland"}])
    assert [one["nation"] for one in scouting.known_players(career[0])] == ["Israel"]
    assert [one["nation"] for one in scouting.league_players(career[0])] == ["Deutschland"]
    # Not merely handed on by the test's game: they have to be asked for.
    asked = [query["props"][0] for _, query in career[1] if "Players" in query.get("list", [""])[0]]
    assert asked and all("Nation.Name" in props for props in asked)


def test_opponent_and_goals(career, monkeypatch):
    bridge, _ = career
    report = opponent.report(bridge)
    assert (report["expected_formation"], report["expected_style"], report["strengths"]) == ("5-2-2-1 DM OM", "Flügelspiel", ["Stark bei Ecken."])
    found = opponent.analysis(bridge)
    assert found["scored"] == {
        "by_minute": {"one_to_fifteen": 2, "ninety_plus": 0}, "from": {"six_yard_box": 1}, "shot_types": {"Platzierter Schuss": 8},
        "assists_from": {"own_half": 1}, "assist_types": {}, "findings": ["9 von 14"]}
    assert found["formations"]["used"]["in_possession"][0]["minutes_per_chance"] == 53
    monkeypatch.setitem(ONES, "Team.NextFixture", {"HomeTeam.Name": "1. FC Köln"})
    # At home the away team is the opponent.
    monkeypatch.setitem(ONES, "Team.NextFixture.AwayTeam", {"Name": "TSG Hoffenheim"})
    assert (opponent.report(bridge)["opponent"], opponent.report(bridge)["venue"]) == ("TSG Hoffenheim", "home")


def test_tactic(career):
    bridge, _ = career
    rated = tactics.effectiveness(bridge)
    assert (rated["overall"], rated["in_use"], rated["player_buy_in"]) == (58, True, {"advice_for_component": "Gut"})
    assert rated["player_ability"] == {"advice_for_component": None, "capability_score": 62}
    assert rated["tactical_understanding"] == {"passing_style": {"match_exposure": 34}}
    assert tactics.bench(bridge)["bench"] == [{"id": 1, "name": "Holder"}]
    told = tactics.player_instructions(bridge)
    assert told["players"][0]["in_possession"] == [{"group": "PassingRisk", "instruction": "take_more_risks", "set_by_role": False}]
    assert told["players"][0]["out_of_possession"] == [{"group": "TriggerPress", "instruction": "higher_pressing_intensity", "set_by_role": True}]
    assert "unanswered" not in told
    assert tactics.recommended_styles(bridge) == ["VerticalTikiTaka", "WingPlay"]


def test_player_at_a_glance(career):
    result = condition.player_development(career[0], 1)
    assert result["feet"] == {"left": {"level": 2, "text": "Schwach"}, "right": {"level": 6, "text": "Sehr stark"}}
    assert (result["traits"], result["ability_stars"], result["focus"], result["trained_role_id"]) == (["Versucht lange Pässe"], [3, 3], [18], 7)
    assert result["positions"] == [{"name": "TW", "level": 1}, {"name": "M (Z)", "level": 6}]
    assert result["focus_options"] == [{"name": "Passspiel", "recommended": True, "attributes": [18]}]


def test_league(career):
    bridge, _ = career
    assert league.rival_player(bridge, "union", "keml")["attributes"]["technical"][1]["value"] == "9-12"
    assert [match["played"] for match in league.rival_matches(bridge, "union")["matches"]] == [True, True, False]
    # The friendly doesn't count, and away from home "for" is the away side.
    union = next(club for club in league.performance(bridge)["clubs"] if club["team"] == "Union Berlin")
    assert (union["matches"], union["per_match"]["goals_for"], union["per_match"]["xg_against"]) == (1, 1, 1.5)
    found, = league.cup(bridge)["cups"]
    assert (found["competition"], found["round"], found["ties"][0]["home_score"]) == ("DFB-Pokal", "1. Runde", None)
    assert league.competitions(bridge)["playable_leagues"] == {"Deutschland": ["Bundesliga"]}
    assert league.inbox(bridge)["messages"][0]["read"] is True
    assert club.team_index(bridge, "u19") == (1, "1. FC Köln U19")
    with pytest.raises(BridgeError, match="There are: 1. FC Köln, 1. FC Köln U19"):
        club.team_index(bridge, "köln ")
    assert player.season(bridge)["players"][0]["minutes"] == 180


@pytest.mark.parametrize(("shown", "found"), [
    ("V/FV (RL), ST (Z)", {"DR", "DL", "WBR", "WBL", "ST"}), ("DM, M/OM (Z)", {"DM", "MC", "AMC"}), ("TW", {"GK"}),
    ("D/WB (R), AM (LC)", {"DR", "WBR", "AML", "AMC"}), ("守门员", set()), (None, set())])
def test_positions_from_the_games_text(shown, found):
    assert positions(shown) == found


def test_inbox_texts_only_of_read_messages(fake):
    bridge, answers, requests = fake
    messages = [{"NewsTitleString": "Neu", "NewsItemHasBeenRead": False}, {"NewsTitleString": "Angebot", "NewsItemHasBeenRead": True}]

    def get(q):
        place = int(q.get("skip", ["0"])[0])
        return 200, {"items": [{"values": one | ({"NewsBodyString": "Er könnte helfen."} if "NewsBodyString" in q["props"][0] else {})} for one in messages[place:]]}

    answers["/get"] = get
    found = league.inbox(bridge, with_text=True)["messages"]
    assert "text" not in found[0]
    assert found[1]["text"] == "Er könnte helfen."
    assert [query["skip"] for _, query in requests if "NewsBodyString" in query["props"][0]] == [["1"]]
