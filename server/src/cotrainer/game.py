"""Reads from the game, one function per question. Which property paths answer it lives here, not in the plugin."""

import math
from typing import Any

from .bridge import Bridge, BridgeError

# Our field name -> the game's property path on a player.
SQUAD_FIELDS = {
    "id": "UniqueId",
    "name": "Name",
    "age": "Age",
    "positions": "PositionCombinedString",
    "best_role": "BestRole",
    "nation": "Nation.Name",
    "condition": "Condition",
    "sharpness": "Sharpness",
    "injured": "IsInjured",
    "morale": "MoraleString",
    "average_rating": "AverageRating",
}


def status(bridge: Bridge) -> dict[str, Any]:
    result = dict(bridge.get("/status"))
    try:
        # The manager's club is missing when no save is open.
        human = _record(bridge, "Human", ["Name", "Club.Name", "Team.Name"])
        date = _record(bridge, "game", ["CurrentGameDate"])
    except BridgeError as error:
        return result | {"career_loaded": False, "detail": str(error)}
    return result | {
        "career_loaded": bool(human.get("Club.Name")),
        "manager": human.get("Name"),
        "club": human.get("Club.Name"),
        "team": human.get("Team.Name"),
        "game_date": date.get("CurrentGameDate"),
    }


def squad(bridge: Bridge) -> dict[str, Any]:
    answer = bridge.get("/squad", [("props", ",".join(SQUAD_FIELDS.values()))])
    players, unanswered = [], {}
    for item in answer["items"]:
        values = item["values"]
        player = {field: values.get(path) for field, path in SQUAD_FIELDS.items()}
        player["condition"] = _or_none(player["condition"], -1)
        player["average_rating"] = _rating(player["average_rating"])
        players.append(player)
        # Say what the game left open instead of passing silence off as "no value".
        for path in [*item.get("pending", []), *item.get("errors", {})]:
            unanswered[path] = unanswered.get(path, 0) + 1
    result: dict[str, Any] = {"count": len(players), "players": players}
    if unanswered:
        result["unanswered"] = unanswered
    return result


def _or_none(value: Any, placeholder: Any) -> Any:
    """The game's stand-in for "no value" as None, e.g. condition -1 for some injured players."""
    return None if value == placeholder else value


def _rating(value: float | None) -> float | None:
    """0 means no rated match yet. Cut, not rounded, to two decimals like the game's screens: 7.1999998 shows as 7.19."""
    return math.floor(value * 100) / 100 if value else None


def _record(bridge: Bridge, root: str, paths: list[str]) -> dict[str, Any]:
    return bridge.get("/get", [("root", root), ("props", ",".join(paths)), ("contexts", True)])["values"]
