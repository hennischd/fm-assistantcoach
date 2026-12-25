"""Who should come on around the 60th and the 75th minute of the next match, planned before kick-off.

The plan starts from the eleven matchup.py suggests. What wears a starter out, and when that is enough to come off early, are
our own guide values, not the game's. The result holds codes and numbers; the page words them. Nothing is changed in the game."""

from collections.abc import Callable
from datetime import date
from typing import Any

from . import matches, scouting, workload
from .bridge import Bridge, BridgeError

EARLY, LATE = 60, 75
# At each time. Together that leaves one of the usual five changes for an injury or the course of the match.
_AT_ONCE = 2
# Condition is only known for today: with more days than this to go a tired player has recovered.
TIRED_FOR = 2
# The game counts minutes over 14 days. Beyond a week many of them no longer count on the day of the match.
_MINUTES_FOR = 7
# With the match after close behind, less than the usual limit is reason enough to spare somebody: two full matches' worth.
_MANY_BEFORE_SHORT_BREAK = 150
# The game's number for stamina, and below what the legs get heavy before the end.
_STAMINA, _LOW_STAMINA = 43, 12
# From this weight on a starter comes off early, sooner still if the next match is close.
_HEAVY, _HEAVY_BEFORE_SHORT_BREAK = 3, 2
# Points of the index a substitute may lack to come on early, and to be worth it at all.
_CLOSE, _TOO_FAR = 15, 20
# What a short appearance is worth to somebody who needs match practice, in points of the index.
_PRACTICE = 5
# Who is worn themselves is no help. The game's risk factor doesn't rule anybody out: it also names a lack of match practice.
_WORN = {"condition", "minutes"}
# Centre-backs run less, and a settled defence isn't changed without need.
_CENTRE = {"DC", "SW"}

# The plan made last, so that the live view brings on the same players. Only for the match it was made for.
_last: dict[str, Any] = {}

Value = Callable[[dict[str, Any], Any], dict[str, Any] | None]


def next_match(bridge: Bridge, day: str | None) -> dict[str, Any] | None:
    """The match after the one on that day, None if the game names none."""
    try:
        coming = matches.matches(bridge)["upcoming"]
    except BridgeError:
        return None
    after = min((one for one in coming if one["date"] and day and one["date"][:10] > day[:10]), key=lambda one: one["date"], default=None)
    if after is None:
        return None
    days = (date.fromisoformat(after["date"][:10]) - date.fromisoformat(day[:10])).days
    return {"opponent": after["opponent"], "date": after["date"], "days": days, "short": days < workload.SHORT_BREAK}


def plan(
    eleven: list[tuple[Any, dict[str, Any] | None]], bench: list[dict[str, Any]], states: dict[int, dict[str, Any]], days: int | None,
    after: dict[str, Any] | None, value: Value,
) -> dict[str, Any]:
    """The changes for the places with their starters. days are those until the match, after is next_match()'s answer."""
    short = bool(after and after["short"])
    wanted = []
    for place, player in eleven:
        if player is None or place.position == "GK":
            continue
        reasons, weight = _reasons(player, states[player["id"]], days, short, place.position)
        if reasons:
            wanted.append((weight, states[player["id"]].get("minutes_14_days") or 0, place, player, reasons))
    wanted.sort(key=lambda item: (-item[0], -item[1]))

    free = [one for one in bench if not _WORN & {reason["code"] for reason in _reasons(one, states[one["id"]], days, short)[0]}]
    changes: list[dict[str, Any]] = []
    without: list[dict[str, Any]] = []
    for weight, _, place, player, reasons in wanted:
        now = value(player, place)
        options = [(found["total"] + _PRACTICE * _needs_practice(states[one["id"]]), one, found) for one in free if (found := value(one, place))]
        if now:
            options = [option for option in options if option[2]["total"] >= now["total"] - _TOO_FAR]
        off = _off(player, place, now)
        if not options:
            # Heavy legs near the end alone need no warning.
            if weight > 1:
                without.append({"off": off, "reasons": reasons})
            continue
        _, best, found = max(options, key=lambda option: option[0])
        heavy = weight >= (_HEAVY_BEFORE_SHORT_BREAK if short else _HEAVY)
        close = now is None or found["total"] >= now["total"] - _CLOSE
        minute = next((minute for minute in ([EARLY, LATE] if heavy and close else [LATE])
                       if sum(change["minute"] == minute for change in changes) < _AT_ONCE), None)
        if minute is None:
            continue
        free.remove(best)
        changes.append({"minute": minute, "off": off, "reasons": reasons, "on": _on(best, found, states[best["id"]])})
    if len(changes) < _AT_ONCE:
        taken = {change["off"]["id"] for change in changes} | {one["off"]["id"] for one in without}
        rest = [(place, player) for place, player in eleven if player and player["id"] not in taken and place.position not in {"GK", *_CENTRE}]
        changes += _practice(rest, free, states, value, _AT_ONCE - len(changes))
    changes.sort(key=lambda change: change["minute"])
    return {"changes": changes, "without_cover": without, "next_match": after, "condition_counts": _soon(days, TIRED_FOR)}


def _practice(
    places: list[tuple[Any, dict[str, Any]]], free: list[dict[str, Any]], states: dict[int, dict[str, Any]], value: Value, most: int,
) -> list[dict[str, Any]]:
    """With changes to spare, short appearances for those who lack match practice: the best of them where they are missed least."""
    pairs = []
    for place, player in places:
        now = value(player, place)
        for one in free:
            if now and _needs_practice(states[one["id"]]) and (found := value(one, place)) and found["total"] >= now["total"] - _TOO_FAR:
                pairs.append((found["total"] - now["total"], place, player, now, one, found))
    pairs.sort(key=lambda pair: -pair[0])
    changes: list[dict[str, Any]] = []
    used: set[Any] = set()
    for _, place, player, now, one, found in pairs:
        if len(changes) < most and not used & {player["id"], one["id"]}:
            used |= {player["id"], one["id"]}
            # No reasons: nothing speaks against the starter.
            changes.append({"minute": LATE, "off": _off(player, place, now), "reasons": [], "on": _on(one, found, states[one["id"]])})
    return changes


def _off(player: dict[str, Any], place: Any, now: dict[str, Any] | None) -> dict[str, Any]:
    return {"id": player["id"], "name": player["name"], "position": place.slot["position_in_possession"], "points": now and round(now["total"], 1)}


def _on(player: dict[str, Any], found: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    return {"id": player["id"], "name": player["name"], "points": round(found["total"], 1), "condition": state["condition"],
            "sharpness": state["sharpness"], "needs_practice": _needs_practice(state), "game_risk": state.get("injury_risk_reason")}


def remember(day: str | None, opponent: str | None, found: dict[str, Any]) -> None:
    _last.clear()
    _last.update(match=(str(day)[:10], opponent), on={change["off"]["id"]: change["on"]["id"] for change in found["changes"]})


def planned(day: str | None, opponent: str | None) -> dict[Any, Any]:
    """Who was to replace whom in this match, by id. Empty if no plan was made since the co-trainer started."""
    return _last["on"] if _last.get("match") == (str(day)[:10], opponent) else {}


def _reasons(
    player: dict[str, Any], state: dict[str, Any], days: int | None, short: bool, position: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Why somebody shouldn't play to the end, and how much that weighs."""
    reasons, weight = [], 0
    condition, sharpness, minutes = state["condition"], state["sharpness"], state.get("minutes_14_days") or 0
    if _soon(days, TIRED_FOR) and condition is not None and condition < workload.TIRED:
        reasons.append({"code": "condition", "condition": condition})
        weight += 4 if condition < workload.VERY_TIRED else 2
    if _soon(days, _MINUTES_FOR) and minutes >= (_MANY_BEFORE_SHORT_BREAK if short else workload.MANY_MINUTES):
        reasons.append({"code": "minutes", "minutes": minutes})
        weight += 3 if minutes >= workload.VERY_MANY_MINUTES else 2 if minutes >= workload.MANY_MINUTES else 1
    if risk := state.get("injury_risk_reason"):
        reasons.append({"code": "game_risk", "text": risk})
    if rusty := sharpness is not None and sharpness < workload.RUSTY:
        reasons.append({"code": "sharpness", "sharpness": sharpness})
    # The risk factor is often just the lack of match practice, so the two count once.
    if risk or rusty:
        weight += 2
    stamina = scouting.middle(player["attributes"].get(_STAMINA))
    if position not in _CENTRE and stamina is not None and stamina < _LOW_STAMINA:
        reasons.append({"code": "stamina", "stamina": player["attributes"][_STAMINA]})
        weight += 1
    return reasons, weight


def _needs_practice(state: dict[str, Any]) -> bool:
    return state.get("minutes_14_days") == 0 and state["sharpness"] is not None and state["sharpness"] < workload.RUSTY


def _soon(days: int | None, limit: int) -> bool:
    return days is None or days <= limit
