"""The rules of thumb for the match being played. Names and numbers are made up."""

import json
from importlib import resources

import pytest

from cotrainer import suggestions

OPTIONS = {
    "passing": "PassingStyleNone", "tempo": "HigherTempo", "width": "TeamWidthNone", "line_of_engagement": "LineOfEngagementMid",
    "defensive_line": "HigherDefensiveLine", "pressing": "PressingIntensityHigher", "defensive_transition": "DefenceTransitionCounterpress"}
PEOPLE = {
    21: {"positions": {"DL"}, "stars": 3}, 22: {"positions": {"ST"}, "stars": 2.5}, 23: {"positions": {"ST", "AML"}, "stars": 3.5}}


def player(number, position, **more):
    return {"id": number, "name": f"P{number}", "position_in_possession": position, "position_out_of_possession": position, "condition": 85,
            "rating": 6.9, "came_on": None, "came_off": None, "yellow_card": 0, "red_card": 0} | more


def match(time="62:10", score=(1, 1), players=(), ours=None, theirs=None, bench=None, **more):
    team = {"red_cards": 0, "xg": 1, "possession": 50, "shots_on_target": 3, "pass_completion": 85, "passes": 300}
    return {
        "time": time, "period": "SecondHalf", "goals_for": score[0], "goals_against": score[1],
        "team_stats": team | (ours or {}), "opponent_stats": team | (theirs or {}), "advice": [], "taken_off": [],
        "players": list(players) or [player(1, "GK", condition=60), player(5, "DL"), player(9, "ST")],
        "bench": [player(number, None, condition=99) for number in (21, 22, 23)] if bench is None else bench} | more


def suggest(now, options=OPTIONS, people=PEOPLE):
    return suggestions.suggest(now, options, "Offensiv", people)


def changes(found):
    return {one["reason"]: [(change["menu"], change["now"], change["to"]) for change in one["changes"]] for one in found["instructions"]}


def test_nothing_to_do():
    found = suggest(match())
    assert (found["state"], found["substitutions"], found["instructions"]) == ("ready", [], [])


def test_early_and_over():
    assert suggest(match("03:00"))["state"] == "early"
    assert suggest(match("90:00", period="FullTime", players=[player(9, "ST", condition=40)]))["state"] == "over"
    assert suggest(match(None))["state"] == "unknown"


@pytest.mark.parametrize("time, period, substitutions, instructions, state", [
    ("84:00", "SecondHalf", 1, 1, "ready"), ("86:00", "SecondHalf", 0, 1, "ready"), ("93:00", "SecondHalf", 0, 0, "late"), ("93:00", "ExtraTimeFirstHalf", 1, 1, "ready")])
def test_nothing_new_when_it_is_too_late(time, period, substitutions, instructions, state):
    found = suggest(match(time, score=(0, 1), period=period, players=[player(9, "ST", condition=50)]))
    assert (len(found["substitutions"]), found["instructions"] != [], found["state"]) == (substitutions, bool(instructions), state)


def test_takes_off_the_tired_and_the_weak_for_the_best_who_fits():
    found = suggest(match(players=[player(1, "GK", condition=50), player(5, "DL", rating=6.1, yellow_card=1), player(9, "ST", condition=58)]))["substitutions"]
    assert [(one["off"]["name"], one["reasons"], one["on"]["name"]) for one in found] == [("P9", ["tired"], "P23"), ("P5", ["weak", "booked"], "P21")]


@pytest.mark.parametrize("time, more, reasons", [
    ("30:00", {"condition": 65}, []), ("30:00", {"condition": 55}, ["tired"]), ("61:00", {"condition": 65}, ["tired"]),
    ("61:00", {"condition": 65, "rating": 7.8}, []), ("30:00", {"rating": 6.0}, []), ("61:00", {"yellow_card": 1}, ["booked"]),
    ("50:00", {"yellow_card": 1}, []), ("61:00", {"condition": 50, "red_card": 1}, [])])
def test_reasons_to_come_off(time, more, reasons):
    found = suggest(match(time, players=[player(5, "DL", **more)]))["substitutions"]
    assert [one["reasons"] for one in found] == ([reasons] if reasons else [])


def test_only_who_is_fresh_fits_and_was_not_on_comes_on():
    bench = [player(21, None, condition=99), player(22, None, condition=66), player(23, None, condition=99, came_off=50)]
    (one,) = suggest(match(players=[player(9, "ST", condition=60)], bench=bench))["substitutions"]
    assert one["on"] is None


def test_nobody_comes_on_twice_and_five_changes_are_enough():
    tired = [player(9, "ST", condition=50), player(10, "ST", condition=55), player(11, "ST", condition=60)]
    assert [one["on"] and one["on"]["name"] for one in suggest(match(players=tired))["substitutions"]] == ["P23", "P22", None]
    used = [player(number, "MC", came_on=46) for number in range(30, 34)]
    assert len(suggest(match(players=tired + used))["substitutions"]) == 1
    found = suggest(match(players=tired + used, taken_off=[player(40, None, came_on=30, came_off=60)]))
    assert (found["changes_made"], found["substitutions"]) == (5, [])


@pytest.mark.parametrize("minutes, period, no_changes", [
    ((55, 67, 78), "SecondHalf", "windows"), ((55, 67, 67), "SecondHalf", None), ((45, 55, 67), "SecondHalf", None),
    ((20, 30, 40), "HalfTime", None), ((45, 55, 55, 67, 67), "SecondHalf", "changes")])
def test_changes_need_a_window_except_at_half_time(minutes, period, no_changes):
    on = [player(30 + i, "MC", came_on=minute) for i, minute in enumerate(minutes)]
    found = suggest(match("80:00", period=period, players=[player(9, "ST", condition=50), *on]))
    assert (found["no_changes"], len(found["substitutions"])) == (no_changes, 0 if no_changes else 1)


def test_somebody_without_a_known_position_stays_on():
    assert suggest(match(players=[player(30, None, condition=40)]))["substitutions"] == []


@pytest.mark.parametrize("text, limits", [
    ("Von bis zu 12 Spielern auf der Bank können in 3 Wechselzeitpunkten maximal 5 eingesetzt werden", (5, 3)),
    ("Maximal 7", (7, None)), ("Something we can't read", (5, 3)), (None, (5, 3))])
def test_limits_in_the_rule(text, limits):
    assert suggestions.limits(text) == limits


@pytest.mark.parametrize("given, reason, expected", [
    ({"score": (0, 1)}, "chasing", [("mentality", "Offensiv", "more_attacking"), ("tempo", "higher", "much_higher"), ("line_of_engagement", "mid", "high")]),
    ({"score": (1, 0), "time": "80:00"}, "protect", [("mentality", "Offensiv", "more_defensive"), ("tempo", "higher", "standard"), ("defensive_transition", "counterpress", "standard")]),
    ({"score": (3, 0), "time": "70:00"}, "save_legs", [("tempo", "higher", "standard"), ("pressing", "more", "balanced")]),
    ({"ours": {"red_cards": 1}}, "man_down", [("line_of_engagement", "mid", "low"), ("pressing", "more", "balanced")]),
    ({"theirs": {"red_cards": 1}}, "man_up", [("width", "standard", "wider"), ("pressing", "more", "much_more")]),
    ({"ours": {"possession": 60, "xg": 0.4}, "theirs": {"xg": 1.2}}, "countered", [("defensive_line", "higher", "standard"), ("defensive_transition", "counterpress", "standard")]),
    ({"ours": {"possession": 40, "xg": 0.4}, "theirs": {"xg": 1.2}}, "under_pressure", [("line_of_engagement", "mid", "low"), ("defensive_line", "higher", "standard")]),
    ({"ours": {"possession": 62, "xg": 0.3}, "theirs": {"xg": 0.5}}, "harmless", [("tempo", "higher", "much_higher"), ("width", "standard", "wider")]),
    ({"ours": {"pass_completion": 66}}, "loose_passes", [("passing", "balanced", "shorter")]),
])
def test_situations(given, reason, expected):
    assert changes(suggest(match(**given))) == {reason: expected}


def test_a_tired_team_presses_less_and_not_higher():
    tired = [player(5, "DL", condition=72), player(9, "ST", condition=71)]
    assert changes(suggest(match(players=tired))) == {"tired_team": [("pressing", "more", "balanced")]}
    found = changes(suggest(match(players=tired, score=(0, 1))))
    assert "line_of_engagement" not in [menu for menu, *_ in found["chasing"]]


def test_each_menu_only_once_and_never_beyond_its_end():
    options = OPTIONS | {"tempo": "MuchHigherTempo"}
    found = changes(suggest(match(score=(0, 1), theirs={"red_cards": 1}, ours={"possession": 62, "xg": 0.3}), options))
    menus = [menu for one in found.values() for menu, *_ in one]
    assert len(menus) == len(set(menus)) and "tempo" not in menus


def test_what_the_game_did_not_say_is_not_changed():
    now = match(score=(0, 1))
    assert suggestions.suggest(now, {}, None, PEOPLE)["instructions"] == []


def advice(suggestion, minute=60, text=None):
    return [{"minute": minute, "suggestion": suggestion, "text": text}]


@pytest.mark.parametrize("said, instead, why", [
    ("P9 für P22 auswechseln", "P22", "stars"), ("P9 für P21 auswechseln", "P21", "position"), ("P9 für P23 auswechseln", None, None),
    ("P9 ermutigen", None, None)])
def test_staff_on_the_same_player(said, instead, why):
    (one,) = suggest(match(players=[player(9, "ST", condition=60)], advice=advice(said)))["substitutions"]
    assert (one["staff"]["suggestion"], one["staff"]["instead"], one["staff"]["why"]) == (said, instead, why)


def test_old_advice_and_others_do_not_count():
    for given in (advice("P9 auswechseln", 20), advice("P91 auswechseln")):
        (one,) = suggest(match(players=[player(9, "ST", condition=60)], advice=given))["substitutions"]
        assert one["staff"] is None


@pytest.mark.parametrize("said, opposite", [
    ("Tempo verringern", True), ("Tempo erhöhen", False), ("Lower the tempo", True), ("Gegneranweisung für P50 hinzufügen: Tempo verringern", None),
    ("Mehr Flanken schlagen", None)])
def test_staff_on_the_same_menu(said, opposite):
    (one,) = suggest(match(score=(0, 1), advice=advice(said)))["instructions"]
    assert (one["staff"] and one["staff"]["opposite"]) == opposite


@pytest.mark.parametrize("language", ["de", "en"])
def test_the_page_has_a_name_for_every_option(language):
    texts = json.loads((resources.files("cotrainer") / f"page/lang/{language}.json").read_text(encoding="utf-8"))["live"]["menus"]
    for menu, options in suggestions.MENUS.items():
        assert {"name", *(key for key, _ in options)} == texts[menu].keys()
