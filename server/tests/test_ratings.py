"""The index per role, with answers in the shape the game gave on 2026-12-22."""

import json

import pytest

from cotrainer import history, profile, ratings, scouting
from cotrainer.bridge import BridgeError, MatchOn


@pytest.fixture
def kept(tmp_path, monkeypatch):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    return tmp_path


def career(fake, **more):
    bridge, answers, _ = fake
    answers["/status"] = lambda q: (200, {})
    answers["/get"] = lambda q: (200, {"source": {}, "values": {
        "Name": "M", "Club.Name": "C", "Team.Name": "C", "CurrentGameDate": "2026-08-22", **more}})
    return bridge


def test_development_by_season(fake, kept):
    bridge = career(fake)
    days = {
        "2025-08-01": {"1": {"mental/A": 10, "mental/B": 10}}, "2026-05-01": {"1": {"mental/A": 12, "mental/B": 11}, "2": {"mental/A": 5}},
        "2026-08-10": {"1": {"mental/A": 11, "mental/B": 11, "mental/New": 9}, "2": {"mental/A": 5}, "3": {"mental/A": 7}},
        "2026-09-01": {"1": {"mental/A": 20}}}
    (kept / "history-M-C.json").write_text(json.dumps(days))
    changes = history.season_changes(bridge)
    # The last day before 1 July is where this season starts from; what lies ahead of the loaded save doesn't count.
    assert changes[1]["this_season"] == {"since": "2026-05-01", "until": "2026-08-10", "change": -1}
    assert changes[1]["last_season"] == {"since": "2025-08-01", "until": "2026-05-01", "change": 3}
    assert changes[2] == {"this_season": {"since": "2026-05-01", "until": "2026-08-10", "change": 0}, "last_season": None}
    assert changes[3] == {"this_season": None, "last_season": None}


def test_no_game_date_no_development(fake, kept):
    assert history.season_changes(career(fake, CurrentGameDate=None)) == {}


ROLE = {"phase": "in_possession", "position": "DC", "role": "CentreBack", "key": [1, 2], "useful": [3]}


def test_key_attributes_count_twice_and_ranges_by_their_middle():
    assert ratings._fit({1: 20, 2: "8-12", 3: 5}, ROLE) == pytest.approx((20 * 2 + 10 * 2 + 5) / 5 * 5)
    # A useful one may be unknown, a key one may not.
    assert ratings._fit({1: 10, 2: 10}, ROLE) == 50
    assert ratings._fit({1: 10, 3: 10}, ROLE) is None
    assert ratings._fit({1: 10}, ROLE | {"key": [], "useful": []}) is None


def test_what_is_unknown_is_left_out():
    roles, stars = {"k": ROLE}, {"k": {7: [3.0, 4.0]}}
    attributes = {1: 12, 2: 12, 3: 12}
    [plain] = ratings._rated(7, attributes, roles, stars, {"performance": None, "training": None}, ratings.WEIGHTS)
    assert (plain["attributes"], plain["stars"], plain["index"], plain["base"]) == (60, 3.5, 63, 63)
    [full] = ratings._rated(7, attributes, roles, stars, {"performance": 100, "training": 0}, ratings.WEIGHTS)
    assert (full["index"], full["base"]) == (63, 63)
    # Hardly any minutes: the match rating hardly counts.
    [fresh] = ratings._rated(7, attributes, roles, stars, {"performance": 100, "training": 0}, ratings.WEIGHTS | {"performance": 0})
    assert fresh["index"] == 57
    # A solid 7.0 in training lifts nobody, however low the player stands.
    weak, solid = {"k": {7: [1.0, 1.0]}}, {"performance": ratings._performance(7.0), "training": ratings._training(7.0)}
    [young] = ratings._rated(7, {1: 8, 2: 8, 3: 8}, roles, weak, solid, ratings.WEIGHTS)
    assert young["index"] == young["base"] == 33
    # No stars at a position: the game says that the player can't play there.
    assert ratings._rated(8, attributes, roles, stars, {}, ratings.WEIGHTS) == []


def test_compares_with_the_best_who_is_there():
    def one(player_id, index, **more):
        return {"id": player_id, "name": str(player_id), "loaned_out": False, **more, "roles": [
            {"phase": "in_possession", "position": "DC", "role": "CentreBack", "index": 99, "base": index, "attributes": index - 5}]}

    own = {"players": [one(1, 60), one(2, 65), one(3, 90, loaned_out=True)], "attribute_names": {}, "roles_without_attributes": []}
    scouted = {"id": 9, "name": "S", "attributes": {1: 14, 2: 14, 3: 14}, "positions_played": {"DC"}}
    key = "in_possession", "DC", "CentreBack"
    [found] = ratings._compared(own, [scouted], {key: ROLE}, {key: {9: [3.5, 3.5]}})["players"]
    assert found["roles"][0]["own_best"] == {"id": 2, "name": "2", "index": 65} and found["roles"][0]["difference"] == 5
    # Without stars only the attributes of both are weighed.
    [found] = ratings._compared(own, [scouted], {key: ROLE}, None)["players"]
    assert (found["roles"][0]["index"], found["roles"][0]["difference"]) == (70, 10)
    # Nothing known of what counts: nobody to place.
    assert ratings._compared(own, [scouted | {"attributes": {}}], {key: ROLE}, {key: {9: [3.5, 3.5]}})["players"] == []


def test_best_roles():
    def entry(position, index, phase="in_possession"):
        return {"phase": phase, "position": position, "role": "R", "index": index}

    rated = {"roles_without_attributes": [], "players": [
        {"name": "A", "attributes": {}, "roles": [entry("DC", 50), entry("DM", 60), entry("GK", 99, "out_of_possession")]},
        {"name": "B", "attributes": {}, "roles": [entry("DC", 55)]}]}
    assert [(one["name"], one["roles"][0]["index"]) for one in ratings.best_roles(rated)["players"]] == [("A", 60), ("B", 55)]
    assert [one["name"] for one in ratings.best_roles(rated, "dc")["players"]] == ["B", "A"]
    assert ratings.best_roles(rated, role="none")["players"] == []
    with pytest.raises(ValueError, match="phase"):
        ratings.best_roles(rated, phase="attack")


def test_an_older_plugin_only_costs_the_new_figures():
    unread = []

    def refuse(message):
        raise BridgeError(message)

    assert ratings._newer(lambda: refuse("Not on the list of checked reads: GoalsPer90"), {}, unread, "per_90") == {}
    assert unread == ["per_90"]
    with pytest.raises(BridgeError):
        ratings._newer(lambda: refuse("No bridge"), {}, unread, "per_90")


def test_per_90_and_last_season(fake):
    bridge, answers, _ = fake
    asked = []

    def get(q):
        if "list" not in q:
            return 200, {"source": {}, "values": {"Name": "M", "Club.Name": "C", "Team.Name": "C", "CurrentGameDate": "2026-08-22T00:00:00"}}
        asked.append(q["list"][0])
        if "CareerStatsPerSeason" in q["list"][0]:
            rows = [("26-27", 1, 9.0), ("25-26", 10, 7.0), ("25-26", "30", 6.0), ("25-26", "-", 0), ("24-25", 5, 8.0)]
            return 200, {"items": [{"source": {}, "values": {"SeasonYear": y, "Appearances": a, "AverageRating": r}} for y, a, r in rows]}
        return 200, {"items": [
            {"source": {}, "values": {"UniqueId": 1, "Minutes": {"PropertyValue": 90.0}, "GoalsPer90": {"PropertyValue": 0.5, "Count": 1}}},
            {"source": {}, "values": {"UniqueId": 2, "Minutes": {"PropertyValue": 0}, "GoalsPer90": {"PropertyValue": 0.0}}}]}

    answers["/get"], answers["/status"] = get, lambda q: (200, {})
    ratings._seasons.clear()
    found = ratings._per_90(bridge, ratings._FIRST, ["Minutes"])
    assert found[1]["per_90"] == {"goals": 0.5} and found[2]["per_90"] == {}
    assert ratings._last_season(bridge, [1]) == {1: {"average_rating": 6.25, "appearances": 40}}
    # A season that is over isn't asked for twice.
    count = len(asked)
    assert ratings._last_season(bridge, [1]) and len(asked) == count


def test_stops_asking_for_a_season_without_ratings(fake):
    bridge = career(fake)
    _, answers, _ = fake
    single, asked = answers["/get"], []

    def get(q):
        if "list" not in q:
            return single(q)
        asked.append(q["list"][0])
        return 200, {"items": [{"source": {}, "values": {"SeasonYear": "25-26", "Appearances": 34, "AverageRating": None}}]}

    answers["/get"] = get
    ratings._seasons.clear()
    assert ratings._last_season(bridge, list(range(30))) == {} and len(asked) == ratings._ASKED


def test_compares_with_what_was_just_read(fake, monkeypatch):
    bridge = career(fake)
    fresh = {"players": ["fresh"]}
    monkeypatch.setattr(ratings, "rate_squad", lambda bridge: fresh)
    monkeypatch.setattr(ratings, "_recent", {"bridge": bridge, "career": ("M", "C", "2026-08-22"), "at": ratings.time.monotonic(), "squad": "kept"})
    assert ratings.recent(bridge) == "kept"
    career(fake, CurrentGameDate="2026-08-23")
    assert ratings.recent(bridge) is fresh


def test_finds_the_squads_players_in_other_teams(fake):
    bridge = career(fake)
    _, answers, _ = fake
    single, asked = answers["/get"], []

    def get(q):
        if "list" not in q:
            return single(q)
        asked.append(q["list"][0])
        if q["list"] == ["Club.Teams"]:
            return 200, {"items": [{"source": {}, "values": {"Name": name}} for name in ("C", "C U19", "C II")]}
        return 200, {"items": [{"source": {}, "values": {
            "UniqueId": player_id, **dict.fromkeys((ratings._NOW, ratings._LATER), {"MinValue": 12, "MaxValue": 12})}} for player_id in (5, 6)]}

    answers["/get"] = get
    assert [raw["UniqueId"] for raw in ratings._from_other_teams(bridge, {5})] == [5]
    # Never the user's own team, and no further once everybody is found.
    assert asked == ["Club.Teams", "Club.Teams[1].Players"]
    assert [name for name, _ in ratings._other_teams(bridge)] == ["U19", "II"]


def test_ability_and_potential_of_the_whole_squad(fake):
    bridge, answers, _ = fake
    stars = {"CoachCurrentAbilityStarRange": {"MinValue": 14, "MaxValue": 16}, "CoachPotentialAbilityStarRange": {"MinValue": 18, "MaxValue": 18}}

    def get(q):
        if "list" not in q:
            return 200, {"values": {"Team.Name": "C", "Club.Name": "C"}}
        if q["list"] == ["Club.Teams"]:
            return 200, {"items": [{"source": {}, "values": {"Name": name}} for name in ("C", "C II")]}
        players = {"Team.Players": [1], "Club.Teams[1].Players": [5, 6]}[q["list"][0]]
        return 200, {"items": [{"source": {}, "values": {"UniqueId": player_id, **stars}} for player_id in players]}

    answers["/get"] = get
    assert ratings.ability_stars(bridge, {1, 5}, []) == {1: (2.5, 4), 5: (2.5, 4)}


def test_asks_again_for_stars_the_game_has_not_worked_out_yet(fake, monkeypatch):
    bridge = career(fake)
    _, answers, _ = fake
    single, asked = answers["/get"], []
    monkeypatch.setattr(ratings.values, "role", lambda bridge, number, with_ball: f"R{number}")
    marks = {phase: {} for phase in ratings.PHASES}
    source = [("root", "Human"), ("list", "Club.Teams[1].Players"), ("contexts", True)]

    def stars(value):
        return {"MinValue": value, "MaxValue": value}

    def get(q):
        if "list" not in q:
            return single(q)
        asked.append((q["props"][0], tuple(q.get("ctx", ()))))
        value = 14 if asked.count(asked[-1]) > 1 or "InPossession:false" in q.get("ctx", ()) else -1
        return 200, {"items": [{"source": {}, "values": {
            "UniqueId": 5, ratings._NOW: stars(14), ratings._LATER: stars(14),
            "PositionalAbilitiesRoleTable": [{"TacticsRoleID": 1, "CurrentAbilityStars": stars(value)}]}}]}

    answers["/get"] = get
    _, found = ratings._role_stars(bridge, {"GK"}, marks, source, {5})
    assert found["in_possession", "GK", "R1"] == {5: [2, 2]}
    # Only what was open is asked again, and not for players nobody wants to know about.
    assert len(asked) == 3
    asked.clear()
    ratings._role_stars(bridge, {"GK"}, marks, source, {6})
    assert len(asked) == 2

    raw, = ratings.lineup.with_stars(bridge, source, [{"UniqueId": 5, "Name": "P", ratings._NOW: stars(-1), ratings._LATER: stars(-1)}])
    assert (raw["Name"], ratings.lineup.middle(raw[ratings._NOW]), ratings.lineup.middle(raw[ratings._LATER])) == ("P", 2, 2)


def test_asks_for_stars_once_more_after_the_roles(fake, monkeypatch):
    bridge = career(fake)
    _, answers, _ = fake
    single, asked = answers["/get"], []
    monkeypatch.setattr(ratings.profile, "role_marks", lambda: {phase: {} for phase in ratings.PHASES})

    def get(q):
        if "list" not in q:
            return single(q)
        if q["list"] == ["Club.Teams"]:
            return 200, {"items": [{"source": {}, "values": {"Name": name}} for name in ("C", "C U19")]}
        if "Team.Players" in q["list"] or "Team.FilteredPlayers" in q["list"]:
            return 200, {"items": []}
        roles = "PositionalAbilitiesRoleTable" in q["props"][0]
        asked.append("roles" if roles else "stars" if ratings._NOW in q["props"][0] else "details")
        if asked[-1] == "stars":
            # Asked again in the same words as the first time, as the coach's view may hang on them.
            assert "Judge:Team.Manager" in q["ref"]
        value = 14 if "roles" in asked else -1
        return 200, {"items": [{"source": {}, "values": {
            "UniqueId": 5, "Name": "P", "PositionCombinedString": "TW", "PositionalAbilitiesRoleTable": [],
            **dict.fromkeys((ratings._NOW, ratings._LATER), {"MinValue": value, "MaxValue": value})}}]}

    answers["/get"] = get
    one, = ratings.other_team(bridge, "u19")["players"]
    assert (one["stars"], one["potential_stars"]) == (2, 2)
    assert asked == ["stars", "stars", "roles", "roles", "stars", "details"]


def test_another_team_with_stars_roles_and_attributes(fake, monkeypatch):
    bridge = career(fake)
    _, answers, _ = fake
    single = answers["/get"]
    monkeypatch.setattr(ratings.values, "role", lambda bridge, number, with_ball: f"R{number}")
    monkeypatch.setattr(ratings.profile, "role_marks", lambda: {phase: {"R1": {"key": [1], "useful": []}} for phase in ratings.PHASES})

    def player(number, value):
        stars = {"MinValue": 12, "MaxValue": 12}
        return {"source": {}, "values": {
            "UniqueId": number, "Name": f"P{number}", "Age": 18, "PositionCombinedString": "D (C)", "AverageRating": 0,
            "CoachCurrentAbilityStarRange": stars, "CoachPotentialAbilityStarRange": {"MinValue": 16, "MaxValue": 18},
            "FullContract.EndDate": "2027-06-30", "FullContract.Wage": {"DisplayValue": "650 €/W.", "SortValue": 555}, "Minutes": {"PropertyValue": 0},
            "Appearances": 0, "Condition": -1, "IsInjured": number == 6, "CurrentInjury": {"InjuryDurationShort": "6 Wochen"},
            "LoanContract.IsValid": number == 6, "Club.Name": "Osnabrück" if number == 6 else "C", "ContractClub.Name": "C",
            "PlayerTraining.TrainingRating": 7.04, "AttributesMental": [{
                "AttributeTypeInfo": {"ID": 1, "Name": "Mut"},
                "AttributeValues": {"AttributeMinValue": value, "AttributeMaxValue": value, "AttributeImprovementLevel": 1}}],
            "PositionalAbilitiesRoleTable": [
                {"TacticsRoleID": role, "TacticsRoleName": f"Rolle {role}", "CurrentAbilityStars": stars} for role in (1, 2, 3)]}}

    def get(q):
        if "list" not in q:
            return single(q)
        if q["list"] == ["Club.Teams"]:
            return 200, {"items": [{"source": {}, "values": {"Name": name}} for name in ("C", "C U19")]}
        if q["list"] != ["Club.Teams[1].Players"]:
            return 200, {"items": [player(5, 12)] if q["list"] == ["Team.FilteredPlayers"] else []}
        return 200, {"items": [player(5, 12), player(6, 8)]}

    answers["/get"] = get
    whole = ratings.other_team(bridge, "u19")
    first = whole["players"][0]
    assert (whole["team"], len(whole["players"])) == ("C U19", 2)
    assert [one.get("in_first_team_squad_screen") for one in whole["players"]] == [True, None]
    assert (first["stars"], first["potential_stars"], first["training_rating"], first["rising"]) == (1, 3.5, 7.0, 1)
    assert (first["contract_until"], first["wage"]) == ("2027-06-30", "650 €/W.")
    # No match rating, and youth matches the game doesn't count, are left out instead of shown as nothing.
    assert not {"average_rating", "appearances", "minutes", "loan", "injury"} & first.keys()
    # Only the best role for each phase, and the attributes only when asked for one player.
    assert first["roles"].keys() == ratings.PHASES.keys() and first["roles"]["in_possession"].startswith("DC Rolle 1: ")
    assert "attributes" not in first and "names" not in first
    one, = ratings.other_team(bridge, "u19", 6)["players"]
    assert (one["name"], one["attributes"], len(one["roles"])) == ("P6", {"Mut": 8}, 6)
    assert (one["roles"][0]["role"], one["roles"][0]["name"]) == ("R1", "Rolle 1")
    assert (one["loan"]["club"], one["injury"]["expected_absence"]) == ("Osnabrück", "6 Wochen")
    with pytest.raises(BridgeError, match="No player 7 in C U19"):
        ratings.other_team(bridge, "u19", 7)

    answers["/get"] = lambda q: (200, {"items": []}) if q.get("list") == ["Team.Players"] or q.get("list") == ["Team.FilteredPlayers"] else get(q)
    assert [(raw["id"], raw["available"], raw["loaned_out"]) for raw in ratings.rate_youth(bridge)["players"]] == [(5, True, False), (6, False, True)]
    # An older plugin refuses the new part only.
    older = answers["/get"]
    answers["/get"] = lambda q: (400, "Not on the list of checked reads: IsInjured") if "IsInjured" in q["props"][0] else older(q)
    known = ratings.other_team(bridge, "u19")
    assert known["unread"] and known["players"][0]["stars"] == 1 and "wage" not in known["players"][0]
    assert ratings.rate_youth(bridge)["unread"] == ["youth_fitness"]


def test_every_read_is_on_the_list():
    from cotrainer.reads import unchecked
    figures = ",".join(f"{name}Per90" for name in ratings._PER_90.values())
    for place in ("Team.Players", "ScoutingCentreActions.Players"):
        assert unchecked([("root", "Human"), ("list", place), ("props", figures)]) is None
    assert profile.role_marks()


def test_budget_and_values_in_the_users_currency(fake):
    # The wages screen shows 1.2 euros for the pound the game counts in.
    bridge = career(fake, TransferBudget=1_000_000, WageBudget=500_000, WagesData={"CurrentWageBudgetValue": "600.000 €"})
    _, answers, _ = fake
    single = answers["/get"]
    value = {"TransferValueRangeString": "1,2Mio. €", "TransferValueRangeMaxValue": 1_000_000}
    answers["/get"] = lambda q: (200, {"items": [{"values": {"TransferValueRange": value}}]}) if "list" in q else single(q)
    players = [{"pounds": 2_000_000}, {"pounds": 0}, {"pounds": None}]
    assert ratings._budget(bridge, players) == {"transfer_budget": 1_200_000, "currency": "€"}
    assert players == [{"value_up_to": 2_400_000}, {"value_up_to": 0}, {"value_up_to": None}]


@pytest.mark.parametrize("today, until, free", [
    ("2027-01-01T00:00:00", "2027-06-30", "2027-07-01"), ("2026-12-28", "2027-06-30", None), ("2027-06-30", "2027-06-30", "2027-07-01"),
    ("2027-07-01", "2027-06-30", None), ("2027-01-01", None, None), (None, "2027-06-30", None)])
def test_who_soon_costs_no_fee(monkeypatch, today, until, free):
    monkeypatch.setattr(ratings, "status", lambda _: {"game_date": today})
    players = [{"contract_until": until}]
    ratings._free_soon(None, players)
    assert players[0]["free_from"] == free


def test_no_context_twice():
    from cotrainer.reads import unchecked

    search = [("root", "Human"), ("list", "HumanPersonSearch.PersonList"), ("ctx", "Type:2"), ("props", "Name")]
    assert unchecked([*search, ("ctx", "Type:2")]) == "Type given twice"


def test_searching_the_world(fake, monkeypatch):
    bridge = career(fake, WageBudget=1, WagesData={}, TransferBudget=100, PlayerInterestTypeString="Transfer")
    _, answers, requests = fake
    single, looks = answers["/get"], iter([(24, "D (C)"), (24, "ST (C)"), (24, "ST (C)"), (203, "D (C)"), (203, "D (C)")])
    level = {"ActualValue": 2, "MaxValue": 5, "Text": "Minimale Kenntnisse"}
    monkeypatch.setattr(ratings.scouting.time, "sleep", lambda _: None)
    monkeypatch.setattr(ratings, "recent", lambda _: {
        "roles": [ROLE], "attribute_names": {}, "roles_without_attributes": [],
        "players": [{"id": 1, "name": "Now", "loaned_out": False, "roles": [ROLE | {"attributes": 50, "base": 60}]}]})

    def person(number):
        skill = [{"AttributeTypeInfo": {"ID": i, "Name": str(i)}, "AttributeValues": {"AttributeMinValue": 10, "AttributeMaxValue": 16, "PropertyValue": "10-16"}} for i in (1, 2, 3)]
        return {"source": {}, "values": {
            "UniqueId": number, "Name": str(number), "IsPlayer": number != 100, "PositionCombinedString": "D (C)", "ScoutingKnowledgeLevel": level,
            "Club.Name": {101: "C", 102: None}.get(number, "Other"), "AttributesMental": skill,
            "TransferValueRange": {"TransferValueRangeMaxValue": 0 if number < 200 else 90}}}

    def get(q):
        if "list" not in q:
            return single(q)
        assert (q["list"], q["ctx"][0]) == (["HumanPersonSearch.PersonList"], "Type:1")
        if q["props"] == ["UniqueId,PositionCombinedString"]:
            # The strikers are the last search, which stays for a while.
            total, played = next(looks)
            return 200, {"total": total, "items": [{"values": {"UniqueId": 1, "PositionCombinedString": played}}]}
        first = 100 + int(q["skip"][0])
        return 200, {"total": 203, "items": [person(number) for number in range(first, min(first + 200, 303))]}

    answers["/get"] = get
    answers["/player-search"] = lambda q: (200, {"position": 16})
    found = ratings.rate_search(bridge, "DC")
    assert [query for path, query in requests if path == "/player-search"] == [{"position": ["16"]}]
    assert next(looks, None) is None
    # Neither staff nor the user's own players.
    assert (found["found"], found["interest"], len(found["players"])) == (203, ["Transfer"], 201)
    by_id = {one["id"]: one for one in found["players"]}
    # No club costs nothing; a value of 0 at another club means the price isn't known.
    assert [by_id[number]["value_up_to"] for number in (102, 103, 200)] == [0, None, 90]
    assert (by_id[103]["roles"][0]["difference"], by_id[103]["knowledge"]) == (15, "Minimale Kenntnisse")

    answers["/player-search"] = lambda q: (405, "The bridge only reads: use GET.")
    with pytest.raises(BridgeError, match="too old"):
        ratings.rate_search(bridge, "DC")
    with pytest.raises(ValueError, match="position is one of"):
        ratings.rate_search(bridge, "XX")


def test_a_match_refuses_the_search_and_spares_the_filter(fake):
    bridge, answers, requests = fake
    answers["own"] = {"Club.Name": "1. FC Köln", "Team.Name": "1. FC Köln"}
    answers["/player-search"] = lambda q: (409, "A match is being played. Search again when it's over.")
    with pytest.raises(MatchOn, match="unchanged"):
        scouting.searched(bridge, "DC")
    answers["/player-search"] = lambda q: (409, "The game kept some of the search's quick filters on.")
    with pytest.raises(BridgeError) as refused:
        scouting.searched(bridge, "DC")
    assert not isinstance(refused.value, MatchOn)
    assert [path for path, _ in requests] == ["/player-search"] * 2
