"""Reads from the game, one function per question. Which property paths answer it lives here, not in the plugin."""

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
        players.append({field: values.get(path) for field, path in SQUAD_FIELDS.items()})
        # Say what the game left open instead of passing silence off as "no value".
        for path in [*item.get("pending", []), *item.get("errors", {})]:
            unanswered[path] = unanswered.get(path, 0) + 1
    result: dict[str, Any] = {"count": len(players), "players": players}
    if unanswered:
        result["unanswered"] = unanswered
    return result


def _record(bridge: Bridge, root: str, paths: list[str]) -> dict[str, Any]:
    return bridge.get("/get", [("root", root), ("props", ",".join(paths)), ("contexts", True)])["values"]
