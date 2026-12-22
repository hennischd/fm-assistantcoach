"""The workload check on made-up players; the game isn't involved."""

import pytest

from cotrainer import condition, game, matches, training, workload


def player(number=1, **values):
    return {"id": number, "name": f"P{number}", "condition": 98, "sharpness": 95, "injury_risk_reason": None, "injury": None,
            "match_load": "1 Spiel (90/90 Minuten) in letzten 14 Tagen"} | values


def load(minutes):
    return f"4 Spiele ({minutes}/360 Minuten) in letzten 14 Tagen"


@pytest.fixture
def check(monkeypatch):
    def run(*players, away=(), played=(), upcoming=(), days=(), intensity=None):
        monkeypatch.setattr(game, "squad", lambda bridge: {"players": [
            {"id": item["id"], "on_loan": item["id"] in away, "club": "B" if item["id"] in away else "A", "contract_club": "A"}
            for item in players]})
        monkeypatch.setattr(condition, "squad_condition", lambda bridge: {"players": list(players)})
        monkeypatch.setattr(matches, "matches", lambda bridge: {
            "played": [{"date": day, "opponent": "X"} for day in played],
            "upcoming": [{"date": day, "opponent": "Y"} for day in upcoming]})
        monkeypatch.setattr(training, "managed_training", lambda bridge: {
            "weeks": [{"days": list(days)}], "players": [{"id": item["id"], "intensity": intensity} for item in players]})
        return workload.workload_check(None)
    return run


@pytest.mark.parametrize(("values", "level"), [
    ({}, None),
    ({"condition": 69}, "rest"),
    ({"condition": 84}, "ease"),
    ({"condition": 85}, None),
    ({"match_load": load(330)}, "ease"),
    ({"match_load": load(240)}, "watch"),
    ({"match_load": load(239)}, None),
    ({"match_load": load(267), "injury_risk_reason": "Erschöpfung nach Spiel"}, "ease"),
    ({"injury_risk_reason": "Kürzliche Verletzung"}, "watch"),
    ({"match_load": load(0), "sharpness": 60, "injury_risk_reason": "Wenig Spielpraxis"}, "match_practice"),
    ({"match_load": None, "sharpness": 60}, None),
    ({"condition": None, "sharpness": None, "match_load": None}, None)])
def test_levels(check, values, level):
    found = check(player(**values))["players"]
    assert [item["level"] for item in found] == ([level] if level else [])
    assert all(item["reasons"] for item in found)


def test_urgent_first_without_injured_and_loaned_out(check):
    result = check(player(1, match_load=load(240)), player(2, condition=60), player(3, condition=60),
                   player(4, condition=40, injury={"shortest_absence_days": 9}), away=[3])
    assert [item["id"] for item in result["players"]] == [2, 1]
    assert result["injured"] == [{"id": 4, "name": "P4", "shortest_absence_days": 9}]


def test_breaks_from_the_last_match_on(check):
    breaks = check(played=["2026-08-10", "2026-08-15"], upcoming=["2026-08-18T18:00:00", "2026-08-22"])["breaks"]
    assert [(item["days"], item["short"]) for item in breaks] == [(3, True), (4, False)]


@pytest.mark.parametrize(("text", "minutes"), [
    ("3 Spiele (267/270 Minuten) in letzten 14 Tagen", 267), ("0 games (0/0 minutes) in last 14 days", 0), (None, None), ("–", None)])
def test_minutes_in_any_language(text, minutes):
    assert workload.minutes_played(text) == minutes


def test_half_intensity_is_noted(check):
    tired = player(condition=80)
    assert check(tired, intensity="Normale Intensität")["players"][0]["half_intensity"] is False
    assert check(tired, intensity="Halbe Intensität")["players"][0]["half_intensity"] is True


def test_reasons_are_codes_with_their_values(check):
    found, = check(player(condition=60, match_load=load(267), injury_risk_reason="Erschöpfung"))["players"]
    assert found["reasons"] == [
        {"code": "condition", "condition": 60}, {"code": "minutes", "minutes": 267}, {"code": "game_risk", "text": "Erschöpfung"}]
    found, = check(player(sharpness=60, match_load=load(0)))["players"]
    assert found["reasons"] == [{"code": "no_match", "sharpness": 60}]


def day(date, *sessions, match=False, passed=False):
    return {"date": date, "sessions": list(sessions), "passed": passed} | ({"match": True} if match else {})


def test_plan_leaves_room_around_matches(check):
    good = [day("1", "Leichtes Konditionstraining", "Passstil"), day("2", "Pause", match=True), day("3", "Erholung", "Pause")]
    assert check(days=good)["plan"] == []
    bad = [day("1", "Konditionstraining", "Passstil"), day("2", "Pause", match=True), day("3", "Pressingintensität", "Pause")]
    assert [(item["date"], item["problem"], item["sessions"]) for item in check(days=bad)["plan"]] == [
        ("1", "conditioning_before_match", ["Konditionstraining"]), ("3", "training_after_match", ["Pressingintensität"])]
    assert check(days=[item | {"passed": True} for item in bad])["plan"] == []


def test_plan_in_an_unknown_language(check):
    assert check(days=[day("1", "Repos", match=True), day("2", "Passes")])["plan"] is None
