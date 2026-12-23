"""The index per role, with answers in the shape the game gave on 2026-12-22."""

import json

import pytest

from cotrainer import history, profile, ratings
from cotrainer.bridge import BridgeError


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
    assert (full["index"], full["base"]) == (62, 63)
    # Hardly any minutes: the match rating hardly counts.
    [fresh] = ratings._rated(7, attributes, roles, stars, {"performance": 100, "training": 0}, ratings.WEIGHTS | {"performance": 0})
    assert fresh["index"] == 56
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

    def get(q):
        if q.get("root") == ["game"]:
            return 200, {"source": {}, "values": {"CurrentGameDate": "2026-08-22T00:00:00"}}
        if "CareerStatsPerSeason" in q["list"][0]:
            rows = [("26-27", 1, 9.0), ("25-26", 10, 7.0), ("25-26", "30", 6.0), ("25-26", "-", 0), ("24-25", 5, 8.0)]
            return 200, {"items": [{"source": {}, "values": {"SeasonYear": y, "Appearances": a, "AverageRating": r}} for y, a, r in rows]}
        return 200, {"items": [
            {"source": {}, "values": {"UniqueId": 1, "Minutes": {"PropertyValue": 90.0}, "GoalsPer90": {"PropertyValue": 0.5, "Count": 1}}},
            {"source": {}, "values": {"UniqueId": 2, "Minutes": {"PropertyValue": 0}, "GoalsPer90": {"PropertyValue": 0.0}}}]}

    answers["/get"] = get
    found = ratings._per_90(bridge, ratings._FIRST, ["Minutes"])
    assert found[1]["per_90"] == {"goals": 0.5} and found[2]["per_90"] == {}
    assert ratings._last_season(bridge, [1]) == {1: {"average_rating": 6.25, "appearances": 40}}


def test_every_read_is_on_the_list():
    from cotrainer.reads import unchecked
    figures = ",".join(f"{name}Per90" for name in ratings._PER_90.values())
    for place in ("Team.Players", "ScoutingCentreActions.Players"):
        assert unchecked([("root", "Human"), ("list", place), ("props", figures)]) is None
    assert profile.role_marks()
