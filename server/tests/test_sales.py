"""Who may be sold and who has to stay, on made-up answers; the game isn't involved."""

import pytest

from cotrainer import club, outlook, planning, player, ratings, sales, tactics, values

DAY = "2026-08-22"
ROLES = {"GK": "Keeper", "ST": "Striker", "DC": "Back"}


def person(number, index, stars=3, at="ST", **changes):
    """Index and stars at one position, with the fields of the squad, the outlook and the contract in one."""
    return {"id": number, "name": f"P{number}", "age": 26, "injured": False, "expected_absence": None, "shortest_absence_days": None,
            "loaned_out": False, "borrowed": False, "condition": 100, "sharpness": 100, "average_rating": None, "morale": "Gut", "morale_value": 10,
            "index": index, "stars": stars, "at": at, "ability_stars": 3, "potential_stars": 3, "growth": 0, "leaving": [], "loan_until": None,
            "contract_from": "2024-07-01", "contract_until": "2030-06-30", "value": "1M €", "wage": "5K €/W.", "agreed_playing_time": None,
            "transfer_status": None, "offers": 0, "interested_clubs": 0, "loan": None, "signed": True} | changes


@pytest.fixture
def look(monkeypatch):
    """successors as {position: ids}, for positions that will be thin."""
    def run(*people, places=("ST",), successors=None):
        squad = {one["id"]: one for one in people}
        spots = [{"player_id": None, "position": place, "stars": {one["id"]: one["stars"] for one in people if one["at"] == place}} for place in places]
        monkeypatch.setattr(planning, "read", lambda bridge: (spots, squad))
        monkeypatch.setattr(player, "contracts", lambda bridge: {"players": [one for one in people if one["signed"]]})
        cover = planning.depth(spots, squad)
        counts_at = {option["id"]: entry["position"] for entry in cover for option in entry["players"]}

        def plan(bridge, known, signed):
            assert known == (spots, squad) and set(signed) == {one["id"] for one in people if one["signed"]}
            return {"game_date": DAY, "unreadable": [], "players": [one | {"counts_at": counts_at.get(one["id"])} for one in people],
                    "positions": [{"position": position, "covered": [2, 1, 1], "wanted": 2, "successors": [{"id": number, "counts_at": None, "loaned_out": False} for number in ids]}
                                  for position, ids in (successors or {}).items()]}

        monkeypatch.setattr(outlook, "outlook", plan)
        monkeypatch.setattr(ratings, "recent", lambda bridge: {"players": [
            {"id": one["id"], "roles": [{"phase": phase, "position": one["at"], "role": ROLES[one["at"]], "index": one["index"]} for phase in ratings.PHASES],
             "attributes": {}} for one in people]})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {"lineup": [
            {"id": None, "name": None, **{f"{field}_{phase}": value for phase in ratings.PHASES for field, value in (("position", place), ("role", ROLES[place]))}}
            for place in places]})
        monkeypatch.setattr(club, "transfer_budget", lambda bridge: (500_000, "€", 1.15))
        found = sales.sales(None)
        return found, {one["id"]: one for one in found["candidates"]}, {one["id"]: [why["reason"] for why in one["keep"]] for one in found["keep"]}
    return run


def test_only_who_the_eleven_can_do_without(look):
    # Two points less are chance, so 1 can go; without 3 the eleven would lose five.
    _, may_go, keep = look(person(1, 70), person(2, 68), person(6, 68))
    assert (set(may_go), keep) == ({1, 2, 6}, {})
    _, may_go, keep = look(person(3, 70), person(4, 65), person(5, 60, stars=1))
    assert (keep, may_go[5]["level"]) == ({3: ["eleven", "loans", "injuries"]}, "sell")


def test_an_empty_place_has_no_points(look):
    found, _, keep = look(person(1, 70))
    assert (keep[1], found["keep"][0]["keep"][0]["points"]) == (["eleven", "loans", "injuries"], None)


def test_borrowed_players_are_not_ours_and_leave(look):
    found, may_go, keep = look(person(1, 80, borrowed=True), person(2, 70), person(3, 60))
    assert (found["borrowed"], keep, set(may_go)) == (["P1"], {2: ["loans"]}, {3})


def test_whoever_stands_in_for_the_injured_stays(look):
    hurt = {"injured": True, "expected_absence": "some time"}
    for days, reasons in ((28, {2: ["injuries"]}), (None, {2: ["injuries"]}), (27, {})):
        _, may_go, keep = look(person(1, 71, shortest_absence_days=days, **hurt), person(2, 70), person(3, 60), person(4, 60), person(5, 69, loaned_out=True))
        assert keep == reasons
        # The injured count, as they come back, but now is no time to sell them.
        assert (may_go[1]["level"], [why["reason"] for why in may_go[1]["against"]]) == ("later", ["injured"])


@pytest.mark.parametrize(("changes", "stays"), [
    ({"age": 23, "growth": 0.5}, True), ({"age": 23, "growth": 0.4}, False), ({"age": 24, "growth": 2}, False), ({"age": 19, "growth": None}, True), ({"age": None}, False)])
def test_talents_stay(look, changes, stays):
    _, _, keep = look(person(1, 70), person(2, 70), person(3, 50, stars=1, **changes))
    assert keep.get(3) == (["talent"] if stays else None)


def test_successors_stay_unless_they_leave_as_well(look):
    ending = {"leaving": [{"reason": "contract", "year": 2, "date": "2028-06-30"}]}
    people = [person(1, 70), person(2, 70), person(3, 50, stars=1), person(4, 50, stars=1, **ending)]
    found, may_go, keep = look(*people, successors={"ST": [3, 4]})
    assert (keep, found["keep"][0]["keep"]) == ({3: ["successor"]}, [{"reason": "successor", "positions": ["ST"]}])
    assert may_go[4]["for"] == [*ending["leaving"], {"reason": "not_counted", "position": None}]


def test_who_takes_over(look):
    _, may_go, _ = look(person(1, 70), person(2, 70), person(3, 69), person(4, 50, stars=1))
    starter = next(number for number in (1, 2) if may_go[number]["takes_over"][0]["in"] == "eleven")
    assert may_go[starter]["takes_over"][0]["position"] == "ST"
    counted = {number for number, one in may_go.items() if one["counts_at"]}
    # The third as good as the others moves up into the cover, and nobody has to for whoever isn't counted.
    assert [one["id"] for one in may_go[({1, 2} - {starter}).pop()]["takes_over"]] == [3] and 3 not in counted
    assert (may_go[4]["takes_over"], may_go[4]["against"]) == ([], [])


@pytest.mark.parametrize(("changes", "reason"), [({"injured": True, "shortest_absence_days": 90}, "cover_injured"), ({"injured": True, "shortest_absence_days": 5}, None),
                                                 ({"borrowed": True}, "cover_borrowed"), ({}, None)])
def test_cover_nobody_can_build_on(look, changes, reason):
    found, may_go, _ = look(person(1, 70, stars=4), person(2, 70, stars=4), person(4, 70, stars=1), person(3, 66, stars=3.9, **changes))
    assert [(one["level"], one["against"]) for number, one in may_go.items() if number in (1, 2)] == [
        ("later", [{"reason": reason, "name": "P3"}]) if reason else ("sell", [])] * 2
    assert len({one["id"] for one in found["together"]["players"]} & {1, 2}) == (0 if reason else 1)


def test_thin_cover_asks_for_a_replacement(look):
    _, may_go, _ = look(person(1, 70), person(2, 70))
    assert [(one["level"], one["against"]) for one in may_go.values()] == [
        ("replace", [{"reason": "cover", "position": "ST", "have": 1, "wanted": 2, "stand_in": False, "moved": []}])] * 2


def test_the_only_second_keeper_stands_in(look):
    keepers = person(1, 80, stars=4, at="GK"), person(2, 60, stars=2, at="GK"), person(3, 40, stars=0.5, at="GK")
    _, may_go, _ = look(*keepers, places=("GK",))
    assert may_go[2]["against"] == [{"reason": "cover", "position": "GK", "have": 1, "wanted": 2, "stand_in": True, "moved": []}]
    assert (may_go[2]["level"], may_go[3]["level"]) == ("replace", "sell")
    # With another one about as good either may go.
    _, may_go, _ = look(*keepers, person(4, 58, stars=1.5, at="GK"), places=("GK",))
    assert (may_go[2]["level"], may_go[4]["level"]) == ("sell", "sell")


def test_together_only_as_many_as_the_squad_can_spare(look):
    found, may_go, _ = look(person(1, 70), person(2, 70, value="2M €"), person(3, 70, value="800K € - 3M €"), person(4, 50, stars=1, value=None))
    assert [one["level"] for one in may_go.values()] == ["sell"] * 4
    # Any one of the three can go, but not two. 2 brings the most for certain, and 4 no money anybody knows of.
    assert found["together"] == {"players": [{"id": 2, "name": "P2"}], "value_from": 2_000_000, "value_to": 2_000_000}
    assert (list(may_go), found["transfer_budget"], found["currency"]) == ([2, 1, 3, 4], 500_000, "€")


def test_what_speaks_for_and_against(look):
    loan = {"until": "2027-06-30", "options": [{"name": "Kaufoption", "value": "1Mio. €"}]}
    spare = [person(1, 70), person(2, 70)]
    _, may_go, _ = look(*spare, person(3, 50, stars=1, loaned_out=True, loan=loan), person(4, 50, stars=1, contract_from="2026-02-21", offers=2, interested_clubs=1),
                        person(5, 50, stars=1, contract_from="2026-02-20"))
    assert (may_go[3]["level"], may_go[3]["against"]) == ("later", [{"reason": "loaned_out", "buy_option": "Kaufoption: 1Mio. €"}])
    assert (may_go[4]["level"], may_go[4]["against"]) == ("later", [{"reason": "fresh", "date": "2026-02-21"}])
    assert may_go[4]["for"] == [{"reason": "offers", "count": 2}, {"reason": "interest", "count": 1}, {"reason": "not_counted", "position": None}]
    # Being away is why this one isn't counted, not a lack of quality.
    assert may_go[3]["for"][-1]["reason"] == "eleven"
    assert (may_go[5]["level"], may_go[5]["against"]) == ("sell", [])


@pytest.mark.parametrize(("status", "listed"), [("Gelistet", True), ("Transfer Listed", True), ("Nicht gesetzt", False), ("Not listed", False), (None, False)])
def test_the_transfer_list(look, status, listed):
    _, may_go, _ = look(person(1, 70), person(2, 70), person(3, 50, stars=1, transfer_status=status))
    assert ({"reason": "listed"} in may_go[3]["for"]) == listed


def test_who_has_to_move_when_the_gap_opens_elsewhere():
    squad = {number: person(number, 70, stars=0) for number in range(1, 5)}
    # 3 plays both, and has to help out up front once 1 is gone.
    places = [{"player_id": None, "position": "ST", "stars": {1: 3, 2: 3, 3: 3}}, {"player_id": None, "position": "DC", "stars": {3: 3, 4: 3}}]
    strength = sales._Strength(places, squad, [], [])
    assert {entry["position"]: len(entry["players"]) for entry in strength.cover} == {"ST": 2, "DC": 2}
    assert [entry["position"] for entry in strength.without({1})["short"]] == ["DC"]
    assert [(one["id"], one["from"], one["position"]) for one in strength.moves(1, {"DC"})] == [(3, "DC", "ST")]


def test_without_a_contract_nobody_is_judged(look):
    found, may_go, keep = look(person(1, 70), person(2, 70), person(3, 50, signed=False))
    assert (found["without_value"], 3 in may_go or 3 in keep) == (["P3"], False)


@pytest.mark.parametrize(("shown", "found"), [
    ("800K € - 10,5Mio. €", [800_000, 10_500_000]), ("£1.2M", [1_200_000]), ("950 €", [950]), ("1.250 €", [1250]), ("$2.5M - $3M", [2_500_000, 3_000_000]),
    ("34,5K €/W.", [34_500]), ("5 Quid", []), ("5K € - 6 Quid", []), ("Unverkäuflich", []), (None, [])])
def test_amounts(shown, found):
    assert values.amounts(shown) == found


def test_who_is_on_trial_is_neither_sold_nor_a_reserve(look):
    _, may_go, keep = look(person(1, 70), person(2, 70, trialist=True))
    assert (may_go, set(keep)) == ({}, {1})
