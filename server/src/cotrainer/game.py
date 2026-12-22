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
    "club": "Club.Name",
    "contract_club": "ContractClub.Name",
    "on_loan": "LoanContract.IsValid",
}

# Two lists make up the squad screen. Team.Players is the first team, players out on loan included. The screen's own
# list adds players the game keeps in the club's second team but offers for the first, but it may follow the filter
# set on the screen, so neither is enough alone. The id is the game's "SquadFilter".
SQUAD_LISTS = {
    "first_team": ("Team.Players", []),
    "squad_screen": ("Team.FilteredPlayers", ["FilterListID:1936811628"]),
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
    """Every player of the squad screen, marked with whether they count towards the first-team squad."""
    players: dict[Any, dict[str, Any]] = {}
    unanswered: dict[str, set[Any]] = {}
    for source, (path, contexts) in SQUAD_LISTS.items():
        params = [("root", "Human"), ("list", path), ("props", ",".join(SQUAD_FIELDS.values())), ("contexts", True)]
        for item in bridge.get("/get", params + [("ctx", context) for context in contexts])["items"]:
            values = item["values"]
            key = values.get("UniqueId", item["source"].get("index"))
            # Say what the game left open instead of passing silence off as "no value".
            for name in [*item.get("pending", []), *item.get("errors", {})]:
                unanswered.setdefault(name, set()).add(key)
            if key in players:
                continue
            player = {field: values.get(name) for field, name in SQUAD_FIELDS.items()}
            player["condition"] = _or_none(player["condition"], -1)
            player["average_rating"] = _rating(player["average_rating"])
            player["first_team_squad"] = source == "first_team"
            players[key] = player
    result: dict[str, Any] = {
        "count": len(players),
        "first_team_count": sum(player["first_team_squad"] for player in players.values()),
        "players": list(players.values()),
    }
    if unanswered:
        result["unanswered"] = {name: len(keys) for name, keys in unanswered.items()}
    return result


def _or_none(value: Any, placeholder: Any) -> Any:
    """The game's stand-in for "no value" as None, e.g. condition -1 for some injured players."""
    return None if value == placeholder else value


def _rating(value: float | None) -> float | None:
    """0 means no rated match yet. Cut, not rounded, to two decimals like the game's screens: 7.1999998 shows as 7.19."""
    return math.floor(value * 100) / 100 if value else None


def _record(bridge: Bridge, root: str, paths: list[str]) -> dict[str, Any]:
    return bridge.get("/get", [("root", root), ("props", ",".join(paths)), ("contexts", True)])["values"]
