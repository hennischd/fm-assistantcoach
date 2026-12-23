"""The training plan on made-up players and fixtures; the game isn't involved."""

import pytest

from cotrainer import game, league, matches, profile, schedule, tactics

PLACES = ["GK", "DR", "DC (right)", "DC (left)", "DL", "DM", "MC (right)", "MC (left)", "AMR", "AML", "ST"]
WEAK = {33, 35, 26}  # with 29 the attributes of in_possession_shape
SATURDAYS = ["2026-08-29", "2026-09-05", "2026-09-12", "2026-09-19"]


@pytest.fixture
def plan(monkeypatch):
    def run(ahead=SATURDAYS, today="2026-08-22", played=(), weak=WEAK, instructions=None, values=None, learned=None, in_use=True):
        def match(day):
            return {"date": f"{day}T15:30:00", "opponent": "X", "venue": "away", "competition": "Liga"}

        monkeypatch.setattr(game, "status", lambda bridge: {"game_date": f"{today}T00:00:00"})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {
            "team_instructions": instructions or {}, "lineup": [
                {"id": number, "position_in_possession": place, "position_out_of_possession": place}
                for number, place in enumerate(PLACES)]})
        monkeypatch.setattr(tactics, "effectiveness", lambda bridge: {"in_use": in_use, "tactical_understanding": learned and {
            name: {"overall_effectiveness": value} for name, value in learned.items()}})
        monkeypatch.setattr(profile, "squad_attributes", lambda bridge: {number: {
            "name": f"P{number}", "names": {n: f"A{n}" for n in range(47)},
            "values": {n: 8 if n in weak else 13 for n in range(47)} | (values or {})} for number in range(11)})
        monkeypatch.setattr(matches, "matches", lambda bridge: {
            "team": "Wir", "played": [match(day) for day in played], "upcoming": [match(day) for day in ahead[:3]]})
        monkeypatch.setattr(league, "upcoming", lambda bridge: {"next_matches": [
            {"date": day, "home": "X", "away": "Wir", "competition": "Liga"} for day in ahead]})
        return schedule.training_plan(None)
    return run


def sessions(week):
    return [day["sessions"] for day in week["days"]]


def test_four_weeks_from_the_next_monday(plan):
    result = plan()
    assert [week["starts"] for week in result["weeks"]] == ["2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14"]
    assert plan(today="2026-08-24")["weeks"][0]["starts"] == "2026-08-24"
    for week in result["weeks"]:
        assert len(week["days"]) == 7 and not week["match_assumed"]
        assert week["days"][5]["match"] == {"opponent": "X", "venue": "away", "competition": "Liga"}
        assert all(len(day["sessions"]) == (0 if day["match"] else 3) for day in week["days"])


def test_same_rhythm_repeats_every_other_week(plan):
    # The first week follows no match, so the Saturday before it has to have been one.
    assert [week["same_as"] for week in plan(played=["2026-08-22"])["weeks"]] == [None, None, 1, 2]


def test_the_weakest_area_comes_up_most(plan):
    result = plan()
    assert result["areas"][0]["session"] == "in_possession_shape" and result["areas"][0]["weak"]
    assert result["areas"][0]["held_back_by"][0] == {"id": 1, "name": "P1", "attribute_id": 33, "attribute": "A33", "value": 8}
    for week in result["weeks"]:
        given = [session for day in sessions(week) for session in day if session in schedule.AREAS]
        assert given.count("in_possession_shape") == max(map(given.count, given)) >= 2
        assert all(len(set(day)) == 3 for day in sessions(week) if set(day) & schedule.AREAS.keys())


def test_pressing_only_counts_for_who_presses(plan):
    speed = {42, 39}
    calm, high = (plan(weak=speed, instructions={"pressing": key}) for key in (None, "PressingIntensityHigher"))
    calm, high = (next(area for area in result["areas"] if area["session"] == "line_of_engagement") for result in (calm, high))
    assert calm["weak"] and calm["left_out"]
    assert high["weak"] and not high["left_out"]


def test_two_matches_a_week(plan):
    week = plan(ahead=["2026-08-26", "2026-08-29", "2026-09-05"], played=["2026-08-22"])["weeks"][0]
    monday, tuesday, wednesday, thursday, friday, saturday, sunday = sessions(week)
    assert monday == ["recovery", "individual_development", "rest"]
    assert wednesday == saturday == []
    assert thursday[:2] == sunday[:2] == ["recovery", "rest"]
    # The game takes each kind of match preparation once a week.
    assert tuesday[0] != friday[0] and tuesday[2] != friday[2]


def test_matches_two_days_apart(plan):
    week = plan(ahead=["2026-08-25", "2026-08-27", "2026-08-29"])["weeks"][0]
    assert sessions(week)[2] == ["recovery", "rest", "defensive_positioning"]


def test_a_week_without_a_match(plan):
    week = plan(ahead=["2026-08-29", "2026-09-12"])["weeks"][1]
    assert not any(day["match"] for day in week["days"]) and not week["match_assumed"]
    assert sessions(week)[6] == ["rest"] * 3
    assert "conditioning" in [session for day in sessions(week) for session in day]


def test_assumes_a_match_beyond_the_known_ones(plan):
    weeks = plan(ahead=["2026-08-29"])["weeks"]
    assert [week["match_assumed"] for week in weeks] == [False, True, True, True]
    assert weeks[1]["days"][5]["match"]["opponent"] is None


def test_attributes_the_scouts_are_unsure_of(plan):
    result = plan(values=dict.fromkeys(range(47), "8-12"))
    assert all(area["average"] is None and not area["weak"] for area in result["areas"])
    assert len(result["weeks"]) == 4


LEARNED = {"build_up_strategy": 66, "chance_creation": 72, "in_possession_shape": 65, "line_of_engagement": 40,
           "out_of_possession_shape": 64, "passing_style": 68, "pressing_intensity": 48, "pressing_trap": 44}


def test_what_the_team_has_learned_counts_before_attributes(plan):
    result = plan(learned=LEARNED)
    assert result["basis"] == "learned"
    assert [area["session"] for area in result["areas"] if area["weak"]] == ["line_of_engagement", "pressing_trap", "pressing_intensity"]
    assert not any(area["left_out"] for area in result["areas"])
    given = [session for day in sessions(result["weeks"][0]) for session in day]
    assert given.count("line_of_engagement") >= 2 and given.count("chance_creation") <= 1


@pytest.mark.parametrize("rating", [
    {"learned": LEARNED, "in_use": False}, {"learned": {**LEARNED, "pressing_trap": None}},
    {"learned": {**LEARNED, "pressing_trap": [40, 60]}}])
def test_falls_back_to_attributes(plan, rating):
    result = plan(**rating)
    assert result["basis"] == "average" and result["areas"][0]["session"] == "in_possession_shape"
