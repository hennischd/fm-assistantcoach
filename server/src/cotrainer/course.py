"""Keeps the course of the user's matches as the live view read it: numbers over time, team instructions and advice.

Once a match is left, the reads we may use no longer give the advice or any numbers in between. Without them nobody could tell
afterwards what an advice was worth. It is a file of our own, one per manager and club; the user agreed to it."""

from pathlib import Path
from typing import Any

from . import history, suggestions

# Enough for more than a season with all cups and friendlies.
_MATCHES = 80
# Readings closer than this many minutes say the same, unless the score or an instruction changed.
_STEP = 3
_NUMBERS = ("xg", "shots", "shots_on_target", "crosses", "crosses_completed", "passes", "red_cards")
# These only ever grow during a match.
_GROWING = ("shots", "passes")


def keep(career: dict[str, Any], now: dict[str, Any]) -> None:
    """Adds a reading of live.current(). A full disk or a broken file must not cost the live numbers."""
    minute = suggestions.minute_of(now["time"])
    if minute is None or not now["date"] or not career.get("manager"):
        return
    path = history.file(career, "matches")
    kept = matches(career)
    known = kept.pop(key(now["date"], now["opponent"]), None)
    kept[key(now["date"], now["opponent"])] = add(known, now, minute)
    try:
        history.store(path, dict(list(kept.items())[-_MATCHES:]))
    except OSError:
        pass


def matches(career: dict[str, Any]) -> dict[str, dict[str, Any]]:
    path: Path = history.file(career, "matches")
    try:
        found = history.load(path)
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def key(date: str, opponent: str | None) -> str:
    return f"{date[:10]} {opponent}"


def add(known: dict[str, Any] | None, now: dict[str, Any], minute: int) -> dict[str, Any]:
    reading = {
        # Stoppage time runs past 45, then the second half starts at 45 again. The order of the readings must hold.
        "minute": minute, "goals": [now["goals_for"], now["goals_against"]],
        "for": {name: now["team_stats"].get(name) for name in _NUMBERS},
        "against": {name: now["opponent_stats"].get(name) for name in _NUMBERS},
        "set": now["suggestions"].get("set") or {},
    }
    last = known["readings"][-1] if known else None
    if known is None or last is None or _fell(last, reading):
        # Fewer shots than before: an older save was loaded and the match is played again.
        known, last = {"readings": [], "advice": [], "own": [], "changes": {}}, None
    readings = known["readings"]
    if last:
        reading["minute"] = max(minute, last["minute"])
        same = all(reading[part] == last[part] for part in ("goals", "set"))
        if len(readings) > 1 and same and reading["minute"] - readings[-2]["minute"] < _STEP and readings[-2]["set"] == last["set"]:
            readings.pop()
    readings.append(reading)

    said = {(one["minute"], one["suggestion"]) for one in known["advice"]}
    known["advice"] += [one for one in now["advice"] if one["minute"] is not None and (one["minute"], one["suggestion"]) not in said]
    for person in [*now["players"], *now["bench"], *now["taken_off"]]:
        if person["name"]:
            known["changes"][person["name"]] = [person.get("came_on"), person.get("came_off")]
    found = [
        *({"menu": change["menu"], "step": change["step"], "to": change["to"], "from": change["now"]}
          for one in now["suggestions"]["instructions"] for change in one["changes"]),
        *({"off": one["off"]["name"], "on": one["on"]["name"]} for one in now["suggestions"]["substitutions"] if one["on"])]
    before = [{name: value for name, value in one.items() if name != "minute"} for one in known["own"]]
    known["own"] += [{"minute": reading["minute"]} | one for one in found if one not in before]
    return known


def _fell(last: dict[str, Any], reading: dict[str, Any]) -> bool:
    return any((reading[side][name] or 0) < (last[side][name] or 0) for side in ("for", "against") for name in _GROWING)
