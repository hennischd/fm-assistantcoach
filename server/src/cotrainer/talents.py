"""How the young players of the squad come along: who improves, who stands still, who needs matches here or on loan.

Everything comes from what the game shows the manager: attributes with their arrows, the coaches' stars, minutes and loans,
and from the attributes history.py kept on earlier game days. From when on something counts is our own rule of thumb.
The result holds codes and numbers; the page words them. Nothing is changed in the game."""

from typing import Any

from . import history, matches, outlook, player, ratings
from .bridge import Bridge

TRENDS = ["up", "flat", "down", "open", "injured"]
STEPS = ["recover", "play", "loan", "second_team", "check_loan", "train", "renew", "keep"]
# Beyond this age players rarely take big steps. The mentoring groups draw the same line.
YOUNG = 23
# How far back a trend looks, and how many days it takes at least to say that somebody stands still.
_SPAN, ENOUGH_DAYS = 90, 28
# So many points or arrows more up than down, or the other way round, are more than chance.
_POINTS, _ARROWS = 2, 3
# Below this share of the possible minutes a talent plays too little; before so many matches it can't be told.
_LITTLE, _ENOUGH_MATCHES = 0.25, 5
# Potential this many stars above today's ability is room worth caring for.
ROOM = 0.5


def talents(bridge: Bridge) -> dict[str, Any]:
    """Everyone of the squad up to YOUNG, those with something to do first."""
    history.record(bridge)
    plan = outlook.outlook(bridge)
    kept, shown = history.recent_changes(bridge, _SPAN), ratings.squad_attributes(bridge)
    seasons = {one["id"]: one for one in player.season(bridge)["players"]}
    played = len(matches.matches(bridge, include_friendlies=False)["played"])
    young = [one for one in plan["players"] if one["age"] and one["age"] <= YOUNG]
    lent = player.out_on_loan(bridge)["players"]
    names = [one["name"] for one in plan["players"] if one["loaned_out"]]
    # The game's list of loans has no ids. Of two with the same name neither can be told.
    loans = {one["name"]: one for one in lent if names.count(one["name"]) == 1}

    players = []
    for one in young:
        number, season = one["id"], None if one["loaned_out"] else seasons.get(one["id"])
        attributes = shown.get(number, {"rising": 0, "falling": 0})
        found = {
            **{field: one[field] for field in (
                "id", "name", "age", "injured", "expected_absence", "borrowed", "loaned_out", "counts_at", "ability_stars", "potential_stars", "growth",
                "contract_until")},
            "rising": attributes["rising"], "falling": attributes["falling"], "record": kept.get(number),
            "playing": _playing(season, played), "loan": _loan(loans.get(one["name"])) if one["loaned_out"] else None}
        found |= _trend(found)
        found["steps_up"] = outlook.steps_up(one, plan["positions"])
        found["steps"] = _steps(found, one["leaving"], played)
        players.append(found)
    players.sort(key=lambda one: (_pressing(one["steps"]), one["trend"] != "up", -(one["growth"] or 0), one["age"]))
    return {
        "game_date": plan["game_date"], "matches": played, "players": players, "unreadable": plan["unreadable"],
        # Those the game doesn't keep in the squad: neither age nor attributes come with its list of loans.
        "other_loans": [one["name"] for one in lent if one["name"] not in names],
        "guide": {"age": YOUNG, "days": _SPAN, "enough_days": ENOUGH_DAYS, "enough_matches": _ENOUGH_MATCHES, "little": round(_LITTLE * 100), "room": ROOM}}


def _playing(season: dict[str, Any] | None, played: int) -> dict[str, Any] | None:
    """Minutes in this season's competitive matches; None for those the game counts elsewhere, as in the second team."""
    if season is None:
        return None
    minutes = season["minutes"] or 0
    return {"minutes": round(minutes), "share": round(minutes / (played * 90) * 100) if played else None,
            "average_rating": season["average_rating"] if minutes else None}


def _loan(loan: dict[str, Any] | None) -> dict[str, Any] | None:
    return loan and {field: loan[field] for field in ("club", "until", "appearances", "average_rating")}


def _trend(one: dict[str, Any]) -> dict[str, Any]:
    """The kept attributes count before the game's arrows. Until enough days are kept, the arrows are a first impression and
    nobody is said to stand still. Who is injured can't train: that says nothing about how they come along."""
    record, arrows = one["record"], _way(one["rising"] - one["falling"], _ARROWS)
    enough = bool(record) and record["days"] >= ENOUGH_DAYS
    way = (_way(record["change"], _POINTS) if enough else 0) or arrows
    trend = "up" if way > 0 else "injured" if one["injured"] else "down" if way < 0 else "flat" if enough else "open"
    return {"trend": trend, "first_impression": not enough}


def _way(balance: int, least: int) -> int:
    return 0 if abs(balance) < least else 1 if balance > 0 else -1


def _steps(one: dict[str, Any], leaving: list[dict[str, Any]], played: int) -> list[str]:
    room = one["growth"] is not None and one["growth"] >= ROOM
    known = played >= _ENOUGH_MATCHES
    little = known and one["playing"] is not None and one["playing"]["share"] < _LITTLE * 100
    fit = not one["injured"]
    here = room and fit and not one["loaned_out"]
    # Good enough for the tactic: matches here. Not planned with: minutes that are few or not yet to be told speak for a loan.
    # Whoever is next in line for a gap of today can't be spared either, though a loan suits those needed only later.
    needed = any(gap["now"] for gap in one["steps_up"])
    play = here and little and (one["counts_at"] is not None or needed)
    spare = here and one["counts_at"] is None and not one["borrowed"] and not needed
    steps = {
        "recover": not fit,
        "play": play,
        "loan": spare and one["playing"] is not None and (little or not known),
        "second_team": spare and one["playing"] is None,
        # How many matches the other club had isn't known; the user's own are the nearest measure.
        "check_loan": fit and room and known and one["loan"] is not None and (one["loan"]["appearances"] or 0) < played * _LITTLE,
        "train": room and one["trend"] in ("flat", "down") and not one["first_impression"] and not one["loaned_out"],
        "renew": room and any(why["reason"] == "contract" for why in leaving),
        "keep": here and needed and not play,
    }
    return [step for step in STEPS if steps[step]]


def _pressing(steps: list[str]) -> int:
    """Nothing has to be done today about somebody injured, or who just stays."""
    return min((STEPS.index(step) for step in steps if step not in ("recover", "keep")), default=len(STEPS))
