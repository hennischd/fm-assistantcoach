"""Team instructions by the names of the game's tactics screen."""

from cotrainer import menus, tactics

# As read from the game on 2026-12-25, next to screenshots of the same tactic.
READ = {
    "tempo": "HigherTempo", "width": "TeamWidthNone", "passing": "PassingStyleMoreDirect", "crossing": "LowCrosses",
    "defensive_line": "DefensiveLineStandard", "defensive_line_behaviour": "DefensiveLineSecondaryStandard",
    "line_of_engagement": "LineOfEngagementMid", "pressing": "PressingIntensityHigher", "pressing_trap": "PressingTrapNone",
    "attacking_transition": "AttackTransitionCounter", "defensive_transition": "DefenceTransitionCounterpress"}


def now(instructions, language="de"):
    return {
        phase: {row["menu"][language]: row["now"][language] for row in rows if "now" in row}
        for phase, rows in menus.by_phase(instructions).items()}


def test_shows_what_the_screen_shows():
    assert now(READ) == {
        "in_possession": {
            "Passspiel": "Vertikaler", "Tempo": "Höher", "Angriffsbreite": "Standard", "Offensives Umschalten": "Konter",
            "Flankenstil": "Flache Flanken"},
        "out_of_possession": {
            "Pressinglinie": "Mittlerer Block", "Defensivlinie": "Standard", "Verhalten Defensivlinie": "Ausgewogen",
            "Pressingauslösung": "Häufiger", "Defensives Umschalten": "Gegenpressing", "Pressingfalle": "Ausgewogen"}}
    assert now(READ, "en")["out_of_possession"]["Line of Engagement"] == "Mid Block"


def test_has_every_menu_of_the_screen_once():
    shown = menus.by_phase(READ)
    assert [len(rows) for rows in shown.values()] == [18, 9]
    fields = [menu["instruction"] for menu in menus._MENUS]
    assert len(set(fields)) == 27 and set(tactics.INSTRUCTIONS) <= set(fields)
    for menu in menus._MENUS:
        keys = [key for option in menu["options"] for key in option["keys"]]
        assert len(keys) == len(set(keys)), menu["instruction"]


def test_other_names_of_an_option():
    assert now({"defensive_line": "HigherDefensiveLine", "crossing": "CrossingStyleNone", "line_of_engagement": "LineOfEngagementHigher"}) == {
        "in_possession": {"Flankenstil": "Ausgewogen"},
        "out_of_possession": {"Pressinglinie": "Hohes Pressing", "Defensivlinie": "Höher"}}


def test_unread_unanswered_and_unknown_stay_apart():
    rows = {row["menu"]["en"]: row for row in menus.by_phase({"tempo": None, "crossing": "NewCrosses"})["in_possession"]}
    assert "now" not in rows["Pass Reception"]
    assert rows["Tempo"]["now"] is None
    assert rows["Crossing Style"]["now"] == "NewCrosses"
