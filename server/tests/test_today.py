"""What the start page calls important, on made-up answers; the game isn't involved."""

import pytest

from cotrainer import condition, game, matches, player, tactics, today, training
from cotrainer.bridge import BridgeError

DAY = "2026-08-22"


def person(number, **changes):
    """Fields of all the reads in one."""
    return {"id": number, "name": f"P{number}", "on_loan": False, "club": "A", "contract_club": "A", "first_team_squad": True,
            "morale": "Gut", "morale_value": 14, "condition": 98, "sharpness": 95, "injury_risk_reason": None, "injury": None, "bans": [],
            "match_load": None, "contract_until": "2029-06-30", "offers": 0} | changes


@pytest.fixture
def look(monkeypatch):
    def run(*people, eleven=(), days=(), asked=None, fails=()):
        def signed(bridge):
            if "contracts" in fails:
                raise BridgeError("no answer")
            return {"players": list(people)}

        def happiness(bridge, player_id):
            if asked is not None:
                asked.append(player_id)
            if "happiness" in fails:
                raise BridgeError("no answer")
            return {"negatives": ["Will mehr spielen"]}

        monkeypatch.setattr(game, "status", lambda bridge: {"club": "A", "game_date": DAY})
        monkeypatch.setattr(game, "squad", lambda bridge: {"players": list(people)})
        monkeypatch.setattr(condition, "squad_condition", lambda bridge: {"players": list(people)})
        monkeypatch.setattr(condition, "player_happiness", happiness)
        monkeypatch.setattr(training, "managed_training", lambda bridge: {"weeks": [{"days": list(days)}], "players": []})
        monkeypatch.setattr(matches, "matches", lambda bridge: {"played": [], "upcoming": []})
        monkeypatch.setattr(tactics, "bench", lambda bridge: {"eleven": [
            {"id": number, "name": number and f"P{number}", "position": "ST"} for number in eleven]})
        monkeypatch.setattr(player, "contracts", signed)
        return today.today(None)
    return run


def brief(found):
    return [(one["topic"], one["urgency"], [each["id"] for each in one["players"]]) for one in found["topics"]]


def test_nothing_to_do(look):
    found = look(person(1), eleven=[1])
    assert (found["topics"], found["less_urgent"], found["unreadable"]) == ([], [], [])


def test_starters_who_cannot_play_and_empty_places(look):
    found = look(person(1, injury={"expected_absence": "2 Wochen"}), person(2, bans=[{"scope": "Bundesliga"}]), person(3, injury={}),
                 person(4, injury={"expected_absence": "1 Tag"}), eleven=[1, 2, None])
    assert brief(found) == [("eleven", "now", [1, 2, None])]
    assert [one["reason"] for one in found["topics"][0]["players"]] == ["injured", "banned", "vacant"]


@pytest.mark.parametrize(("until", "urgency"), [
    ("2026-08-21", None), ("2026-08-22", "now"), ("2026-09-22", "now"), ("2026-09-23", "soon"), ("2027-02-21", "soon"), ("2027-02-22", "later"),
    ("2027-08-22", "later"), ("2027-08-23", None), (None, None)])
def test_contracts_by_how_soon_they_end(look, until, urgency):
    assert brief(look(person(1, contract_until=until))) == ([("contracts", urgency, [1])] if urgency else [])


def test_borrowed_players_are_not_ours_to_sign_or_sell(look):
    ending = {"contract_until": "2027-06-30", "offers": 1, "on_loan": True}
    # Out on loan themselves, their contract still matters.
    assert brief(look(person(1, contract_club="B", **ending), person(2, club="B", **ending))) == [("offers", "now", [2]), ("contracts", "later", [2])]


def test_the_exhausted_before_the_tired_and_starters_first(look):
    found = look(person(1, condition=80), person(2, condition=80), person(3, condition=60), eleven=[2])
    assert brief(found) == [("load", "now", [3, 2, 1])]
    assert brief(look(person(1, condition=80))) == [("load", "soon", [1])]
    # Lacking match practice has its own place on the start page.
    assert brief(look(person(1, sharpness=50, match_load="0 Spiele (0/0 Minuten)"))) == []


def test_low_morale_with_the_reason(look):
    asked = []
    low = [person(number, morale_value=9 - number) for number in range(1, 6)]
    found = look(*low, person(6, morale_value=9), person(7, morale_value=1, first_team_squad=False), person(8, morale_value=1, on_loan=True, club="B"),
                 person(9, morale_value=None), asked=asked)
    assert brief(found) == [("mood", "soon", [5, 4, 3, 2, 1])]
    # Only the unhappiest are asked about, each takes a read.
    assert asked == [5, 4, 3]
    assert [one["bothered_by"] for one in found["topics"][0]["players"]] == [["Will mehr spielen"]] * 3 + [[]] * 2
    assert look(person(1, morale_value=3), fails=["happiness"])["topics"][0]["players"][0]["bothered_by"] == []


def test_training_that_gets_in_the_way_soon(look):
    def week(match, after):
        return [{"date": match, "sessions": ["Pause"], "passed": False, "match": True}, {"date": after, "sessions": ["Passstil"], "passed": False}]

    found = look(days=week(DAY, "2026-08-23"))["topics"][0]
    assert (found["topic"], [one["problem"] for one in found["problems"]]) == ("plan", ["training_after_match"])
    assert look(days=week("2026-08-29", "2026-08-30"))["topics"] == []


def test_at_most_five_and_names_the_rest(look):
    found = look(person(1, offers=1, condition=60, morale_value=3, contract_until="2027-06-30"), eleven=[None],
                 days=[{"date": DAY, "sessions": ["Pause"], "passed": False, "match": True}, {"date": "2026-08-23", "sessions": ["Passstil"], "passed": False}])
    assert [one["topic"] for one in found["topics"]] == ["eleven", "offers", "load", "mood", "plan"]
    assert found["less_urgent"] == ["contracts"]


def test_says_when_contracts_are_missing(look):
    found = look(person(1, condition=60), fails=["contracts"])
    assert (brief(found), found["unreadable"]) == ([("load", "now", [1])], ["contracts"])


def test_starters_the_game_does_not_let_play(look, monkeypatch):
    people = [person(1, trialist=True, not_eligible="trial"), person(2, not_eligible="international", away_until="2026-08-25"),
              person(3, not_eligible="international", away_until="2026-08-24"), person(4, not_eligible="banned")]
    look(*people)
    monkeypatch.setattr(matches, "matches", lambda bridge: {"played": [], "upcoming": [{"date": "2026-08-25T15:00:00"}]})
    monkeypatch.setattr(tactics, "bench", lambda bridge: {"eleven": [{"id": number, "name": f"P{number}", "position": "ST"} for number in (1, 2, 3, 4)]})
    monkeypatch.setattr(today.workload, "check", lambda *given: {"players": [], "plan": []})
    [topic] = today.today(None)["topics"]
    assert [(one["id"], one["reason"]) for one in topic["players"]] == [(1, "trial"), (2, "international"), (4, "ineligible")]
