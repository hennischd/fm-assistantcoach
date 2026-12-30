"""What becomes of the squad in two years, on made-up answers; the game isn't involved."""

from datetime import date

import pytest

from cotrainer import game, outlook, planning, player, ratings
from cotrainer.bridge import BridgeError

DAY = "2026-08-22"


def person(number, **changes):
    """Fields of the squad and the contract in one."""
    return {"id": number, "name": f"P{number}", "age": 25, "condition": 100, "sharpness": 100, "average_rating": None, "morale": "Gut",
            "morale_value": 14, "injured": False, "expected_absence": None, "loaned_out": False, "borrowed": False, "contract_until": "2030-06-30", "loan": None} | changes


@pytest.fixture
def look(monkeypatch):
    """places as (position, {player: stars}), ability as {player: (now, later)}."""
    def run(people, places, ability=None, fails=(), unread=()):
        def contracts(bridge):
            if "contracts" in fails:
                raise BridgeError("no answer")
            return {"players": [one for one in people if one["contract_until"]]}

        def stars(bridge, wanted, missing):
            if "potential" in fails:
                raise BridgeError("no answer")
            missing += unread
            return {one["id"]: (ability or {}).get(one["id"], (3, 3)) for one in people}

        monkeypatch.setattr(game, "status", lambda bridge: {"game_date": DAY})
        monkeypatch.setattr(planning, "read", lambda bridge: (
            [{"player_id": None, "position": position, "stars": known} for position, known in places], {one["id"]: one for one in people}))
        monkeypatch.setattr(player, "contracts", contracts)
        monkeypatch.setattr(ratings, "ability_stars", stars)
        return outlook.outlook(None)
    return run


def reasons(one):
    return [(why["reason"], why["year"]) for why in one["leaving"]]


@pytest.mark.parametrize(("until", "year"), [
    ("2026-06-30", 1), ("2027-06-30", 1), ("2027-08-22", 1), ("2027-08-23", 2), ("2028-06-30", 2), ("2028-08-21", 2), ("2028-08-22", None), (None, None)])
def test_contracts_by_the_year_they_end(until, year):
    found = outlook.prospects(person(1), {"contract_until": until}, (None, None), date.fromisoformat(DAY), False)
    assert (reasons(found), outlook.lost_in(found)) == ([("contract", year)] if year else [], year)


@pytest.mark.parametrize(("age", "keeper", "year"), [(29, False, None), (30, False, 2), (31, False, 1), (35, False, 1), (33, True, None), (34, True, 2), (None, False, None)])
def test_age_and_keepers_last_longer(look, age, keeper, year):
    found = look([person(1, age=age)], [("GK" if keeper else "ST", {1: 3})])["players"][0]
    assert reasons(found) == ([("age", year)] if year else [])


def test_borrowed_players_go_back(look):
    options = [{"name": "Position", "value": "ST (Z)"}, {"name": "Kaufoption", "value": "10Mio. €"}]
    # The contract with their own club is not ours to care about.
    lent = person(1, borrowed=True, contract_until="2027-06-30", loan={"until": "2028-06-30", "options": options})
    entry = look([lent, person(2)], [("ST", {1: 3, 2: 3})])["positions"][0]
    assert (entry["covered"], reasons(entry["leaving"][0]), entry["leaving"][0]["leaving"][0]["buy_option"]) == ([2, 2, 1], [("loan", 2)], "Kaufoption: 10Mio. €")
    assert entry["steps"] == ["loan", "sign"]


def test_what_a_position_loses_and_who_steps_up(look):
    people = [person(1, contract_until="2027-06-30"), person(2, age=30), person(3, age=18), person(4, loaned_out=True), person(5, age=19), person(6, age=31)]
    entry = look(people, [("ST", {1: 3, 2: 3, 3: 2, 4: 3, 5: 1, 6: 2.4})], {3: (2, 4), 5: (1, 5)})["positions"][0]
    assert (entry["covered"], [one["id"] for one in entry["leaving"]]) == ([2, 1, 0], [1, 2])
    # 4 is ready but lent out, 3 grows into it, 5 is too far off even with two years, and 6 is too old.
    assert [(one["id"], one["ready"], one["expected_stars"]) for one in entry["successors"]] == [(4, True, 3), (3, False, 3)]
    assert entry["steps"] == ["renew", "develop"]


def test_the_injured_count_as_they_come_back(look):
    hurt = {"injured": True, "expected_absence": "7 - 9 Monate"}
    # 1 holds the position, 3 is lent out and could step up; both are hurt.
    entry = look([person(1, **hurt), person(2, age=33), person(3, loaned_out=True, **hurt)], [("ST", {1: 3, 2: 3, 3: 3})])["positions"][0]
    assert (entry["covered"], [one["id"] for one in entry["successors"]]) == ([2, 1, 1], [3])
    assert (entry["players"][0]["expected_absence"], entry["successors"][0]["expected_absence"]) == ("7 - 9 Monate", "7 - 9 Monate")


def test_who_is_counted_elsewhere_leaves_a_hole_there(look):
    people = [person(1, age=33), person(2, age=33), person(3), person(4)]
    found = {one["position"]: one for one in look(people, [("DM", {1: 3, 2: 3, 3: 3, 4: 3}), ("ST", {3: 3, 4: 3})])["positions"]}
    assert [(one["id"], one["counts_at"]) for one in found["DM"]["successors"]] == [(3, "ST"), (4, "ST")]
    assert (found["DM"]["steps"], found["ST"]["steps"]) == (["develop", "sign"], [])


def test_the_most_pressing_first(look):
    ending = {"contract_until": "2028-06-30"}
    people = [person(1), person(2), person(3), person(4, **ending), person(5, **ending), person(6, **ending), person(7, contract_until="2027-06-30")]
    found = look(people, [("GK", {1: 3, 2: 3}), ("DL", {3: 3, 4: 3}), ("DR", {5: 3, 6: 3}), ("ST", {7: 3})])
    assert [one["position"] for one in found["positions"]] == ["ST", "DR", "DL", "GK"]


def test_says_what_is_missing(look):
    people, places = [person(1, contract_until="2027-06-30"), person(2, borrowed=True)], [("ST", {1: 3, 2: 3})]
    found = look(people, places, fails=["contracts", "potential"])
    assert found["unreadable"] == ["contracts", "potential"]
    # A loan without a date still ends.
    assert (found["positions"][0]["covered"], found["positions"][0]["leaving"][0]["leaving"][0]["date"]) == ([2, 1, 1], None)
    assert look(people, places, unread=["youth"])["unreadable"] == ["potential"]
    assert look(people, places)["unreadable"] == []


def test_who_is_on_trial_is_not_planned_with(look):
    found = look([person(1), person(2, trialist=True)], [("ST", {1: 3, 2: 3})])
    assert ([one["id"] for one in found["players"]], found["on_trial"], found["positions"][0]["successors"]) == ([1], ["P2"], [])
