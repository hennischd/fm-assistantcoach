"""The analysis after a match and the course kept for it. Names and numbers are made up."""

import copy
import json
from importlib import resources

import pytest

from cotrainer import aftermatch, course, history, live

CAREER = {"manager": "Ich", "club": "SC"}


def reading(minute, xg, opponent_xg, options=None, advice=(), goals=(0, 0), changes=(), date="2026-08-29", instructions=(), substitutions=()):
    team = {name: None for name in live._TEAM}
    people = [{"name": name, "came_on": on, "came_off": off} for name, on, off in changes]
    return {
        "time": f"{minute}:10", "date": date, "opponent": "TSG", "goals_for": goals[0], "goals_against": goals[1],
        "team_stats": team | {"xg": xg, "shots": minute // 5, "passes": minute * 5},
        "opponent_stats": team | {"xg": opponent_xg, "shots": minute // 6, "passes": minute * 4},
        "advice": [{"minute": at, "text": "Weil.", "suggestion": text} for at, text in advice],
        "players": people, "bench": [], "taken_off": [],
        "suggestions": {"instructions": list(instructions), "substitutions": list(substitutions), "set": options or {}}}


def kept(*readings):
    for one in readings:
        course.keep(CAREER, copy.deepcopy(one))
    return course.matches(CAREER)["2026-08-29 TSG"]


def test_advice_followed_and_better_afterwards():
    advice = [(30, "Tempo erhöhen")]
    lower, higher = {"tempo": "standard"}, {"tempo": "higher"}
    found = aftermatch.judge(kept(
        reading(10, 0.1, 0.3, lower), reading(30, 0.2, 0.9, lower, advice), reading(34, 0.2, 1.0, higher, advice), reading(55, 1.2, 1.1, higher, advice)))
    (item,) = found["items"]
    assert (item["by"], item["followed"], item["verdict"], found["from"], found["until"]) == ("staff", True, "better", 10, 55)
    assert item["effect"]["before"] == {"from": 10, "until": 30, "xg": 0.1, "opponent_xg": 0.6, "per_half_hour": -0.75, "conceded_per_half_hour": 0.9}
    assert (item["effect"]["after"]["from"], item["effect"]["after"]["until"]) == (34, 55)


@pytest.mark.parametrize("text, setting, followed", [
    ("Tempo erhöhen", "standard", False), ("Tempo erhöhen", None, None), ("Mannschaft loben", "standard", None), ("Tempo prüfen", "standard", None)])
def test_what_cannot_be_told_stays_open(text, setting, followed):
    set_now = {"tempo": setting}
    (item,) = aftermatch.judge(kept(reading(10, 0, 0, set_now), reading(30, 0.3, 0.3, set_now, [(30, text)]), reading(50, 0.6, 1.0, set_now)))["items"]
    assert item["followed"] is followed
    assert item["verdict"] == ("worse" if followed is False else "unknown")


def test_substitutions_of_the_staff_and_our_own():
    swap = [{"off": {"name": "Neun"}, "on": {"name": "Zwölf"}}]
    found = aftermatch.judge(kept(
        reading(45, 0.5, 0.5, changes=[("Neun", None, None), ("Zwölf", None, None)]),
        reading(60, 0.6, 0.6, advice=[(60, "Zwölf einwechseln")], changes=[("Neun", None, None), ("Zwölf", None, None)], substitutions=swap),
        reading(66, 0.6, 0.7, advice=[(60, "Zwölf einwechseln")], changes=[("Neun", None, 65), ("Zwölf", 65, None)], substitutions=swap),
        reading(88, 0.6, 1.6, changes=[("Neun", None, 65), ("Zwölf", 65, None)])))["items"]
    assert [(one["by"], one["minute"], one["followed"], one["verdict"]) for one in found] == [("staff", 60, True, "worse"), ("own", 60, True, "worse")]
    assert found[1]["detail"] == {"off": "Neun", "on": "Zwölf"}


def own(menu, step):
    return [{"changes": [{"menu": menu, "step": step, "now": "a", "to": "b"}]}]


@pytest.mark.parametrize("goals, conceded, aim, verdict", [
    ((3, 1), (0, 0, 0), "concede_less", "held"), ((3, 1), (0, 0.6, 0.6), "concede_less", "better"), ((3, 1), (0, 0, 0.6), "concede_less", "worse"),
    ((0, 1), (0, 0, 0), "balance", "worse")])
def test_holding_a_lead_is_measured_by_what_is_conceded(goals, conceded, aim, verdict):
    """At 3:1 the advice was to lower the tempo. Fewer chances of one's own are no failure then."""
    options = {"tempo": "lower"}
    (item,) = aftermatch.judge(kept(*(
        reading(minute, xg, opponent_xg, options, goals=goals, instructions=own("tempo", -1) if minute == 71 else ())
        for minute, xg, opponent_xg in zip((51, 71, 75, 93), (0.6, 0.9, 0.9, 0.96), (*conceded[:2], *conceded[1:])))))["items"]
    assert (item["aim"], item["followed"], item["verdict"]) == (aim, False, verdict)


def test_own_suggestions_that_came_too_late_are_left_out():
    swap = [{"off": {"name": "Neun"}, "on": {"name": "Zwölf"}}]
    assert aftermatch.judge(kept(reading(70, 1, 1), reading(86, 1, 1, substitutions=swap), reading(93, 1, 1, instructions=own("tempo", -1))))["items"] == []


@pytest.mark.parametrize("text, menus", [
    ("Entferne Teamanweisung: Schießen bei freier Bahn", {"long_shots": -1}), ("Schießen bei freier Bahn hinzufügen", {"long_shots": 1}),
    ("Entferne Teamanweisung: Flanken verhindern", {"opposing_crosses": 1}), ("Flanken verhindern", {"opposing_crosses": -1}),
    ("Remove team instruction: Shoot On Sight", {"long_shots": -1})])
def test_removing_an_instruction_goes_the_other_way(text, menus):
    assert aftermatch.suggestions.menus_in(text) == menus


def test_sees_that_shooting_on_sight_was_removed():
    advice = [(30, "Entferne Teamanweisung: Schießen bei freier Bahn")]
    (item,) = aftermatch.judge(kept(reading(10, 0, 0, {"long_shots": "more"}), reading(30, 0.2, 0.2, {"long_shots": "more"}, advice),
                                    reading(33, 0.2, 0.2, {"long_shots": "balanced"}, advice), reading(54, 0.4, 0.4, {"long_shots": "balanced"}, advice)))["items"]
    assert (item["followed"], item["aim"], item["verdict"]) == (True, "balance", "same")


def test_too_little_time_is_no_verdict():
    (item,) = aftermatch.judge(kept(reading(80, 1, 1, {"tempo": "higher"}), reading(86, 1, 2, {"tempo": "higher"}, [(86, "Tempo reduzieren")])))["items"]
    assert (item["effect"], item["verdict"]) == (None, "unknown")


def test_keeps_little_and_starts_over_when_played_again():
    whole = kept(*(reading(minute, minute / 100, 0) for minute in range(1, 46)), reading(45, 0.45, 0, goals=(1, 0)))
    assert len(whole["readings"]) < 25 and whole["readings"][-1]["goals"] == [1, 0]
    again = kept(reading(5, 0, 0))
    assert [one["minute"] for one in again["readings"]] == [5]


def test_stoppage_time_does_not_turn_the_clock_back():
    first, second = reading(48, 0.5, 0.5), reading(48, 0.6, 0.5)
    second["time"] = "46:00"
    assert [one["minute"] for one in kept(first, second)["readings"]] == [48, 48]


def test_a_broken_file_or_a_full_disk_costs_nothing(monkeypatch):
    path = history.file(CAREER, "matches")
    path.parent.mkdir(parents=True)
    path.write_text("{", encoding="utf-8")
    assert course.matches(CAREER) == {}

    def full(*_):
        raise OSError("full")

    monkeypatch.setattr(history, "store", full)
    course.keep(CAREER, reading(5, 0, 0))


def numbers(**more):
    return {name: None for name in live._TEAM} | more


def test_findings():
    found = aftermatch.findings(1, 0, numbers(xg=2.1, shots=12, possession=60, crosses=20, crosses_completed=2),
                                numbers(xg=0.8, crosses=24, crosses_completed=4))
    assert [one["topic"] for one in found["worked"]] == ["chances_better", "opposing_crosses_few"]
    assert [one["topic"] for one in found["failed"]] == ["finishing_poor", "own_crosses_few"]
    assert found["worked"][1]["numbers"] == {"crosses": 24, "arrived": 4, "share": 17}
    assert aftermatch.findings(1, 1, numbers(), numbers()) == {"worked": [], "failed": []}


@pytest.mark.parametrize("args, expected", [
    ((2, 0, 2, 1), "earned"), ((0, 0, 2, 1), "unlucky"), ((0, 1, 1, 2), "earned_loss"), ((1, 1, 1, 2), "lucky"), ((1, 0, 1, 1), "even_won"), ((1, 0, None, 1), None),
    ((3, 1, 1.04, 0.56), "earned"), ((3, 1, 1.0, 1.1), "closer_won"), ((0, 2, 1.0, 1.1), "closer_lost"), ((0, 0, 0.35, 0.04), "even_drawn")])
def test_deserved(args, expected):
    assert aftermatch.deserved(*args) == expected


def season(monkeypatch, played):
    def one(index):
        return {"match_index": index, "date": f"2026-08-{25 + index}", "competition": "Liga", "friendly": False, "venue": "home", "opponent": "TSG",
                "played": True, "goals_for": 1, "goals_against": 0, "xg_for": 1.0}

    listed = [one(index) for index in range(played)]
    monkeypatch.setattr(aftermatch.matches, "matches", lambda bridge: {"team": "SC", "played": listed, "upcoming": []})
    raw = {"ExpectedGoals": 1.5, "TotalShots": 20, "PassAttempts": 500, "CrossAttempts": 20}
    monkeypatch.setattr(aftermatch.matches, "match", lambda bridge, index: listed[index] | {
        "team_stats": raw, "opponent_stats": raw, "key_findings": [], "player_of_the_match": None, "player_of_the_match_rating": None,
        "players": [{"id": 1, "name": "A", "rating": 7.1, "goals": 1, "assists": 0, "started": False}]})
    asked = []
    monkeypatch.setattr(aftermatch.matches, "stats", lambda bridge, index, home: asked.append(index) or raw | {"CrossAttempts": 10})
    aftermatch._usual.clear()
    return asked


class Game:
    def get(self, path, query):
        return {"values": {"Name": "Ich", "Club.Name": "SC"}}


def test_whole_analysis(monkeypatch):
    asked = season(monkeypatch, 5)
    game = Game()
    kept(reading(45, 0.4, 0.4, {"tempo": "standard"}), reading(65, 0.5, 0.5, {"tempo": "standard"}, [(62, "Tempo erhöhen")]))
    found = aftermatch.analyse(game)
    assert (found["match"]["match_index"], found["usual_matches"], found["deserved"]) == (4, 4, "even_won")
    crosses = next(one for one in found["numbers"] if one["number"] == "crosses")
    assert (crosses["for"], crosses["usual_for"]) == (20, 10)
    assert found["advice"]["items"][0]["effect"]["after"]["until"] == 90
    assert found["players"]["substitutes"][0]["name"] == "A"
    aftermatch.analyse(game)
    assert len(asked) == 8  # a played match is asked only once
    assert aftermatch.analyse(game, 1)["advice"] is None


def test_no_match_yet_and_no_average_from_a_few(monkeypatch):
    season(monkeypatch, 0)
    assert aftermatch.analyse(Game()) == {"match": None, "played": []}
    season(monkeypatch, 2)
    assert aftermatch.analyse(Game())["usual_matches"] == 0


def test_a_course_of_another_try_is_not_used(monkeypatch):
    season(monkeypatch, 5)
    kept(reading(80, 0.5, 0.5, goals=(3, 0)))
    assert aftermatch.analyse(Game())["advice"] is None


@pytest.mark.parametrize("language", ["de", "en"])
def test_the_page_has_words_for_everything(language):
    texts = json.loads((resources.files("cotrainer") / f"page/lang/{language}.json").read_text(encoding="utf-8"))["analysis"]
    source = (resources.files("cotrainer") / "aftermatch.py").read_text(encoding="utf-8")
    sides = [f"{side}_crosses_{share}" for side in ("own", "opposing") for share in ("many", "few")]
    assert all(topic in sides or f'"{topic}"' in source for topic in texts["topics"])
    assert set(texts["deserved"]) == {"earned", "unlucky", "earned_loss", "lucky", "even_won", "even_lost", "even_drawn", "closer_won", "closer_lost"}
    for aim, extra in (("balance", set()), ("concede_less", {"held"})):
        assert all(set(texts["verdicts"][aim][way]) == {"better", "worse", "same"} | extra for way in ("followed", "ignored"))
