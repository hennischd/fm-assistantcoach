"""Reads from the game, one function per question. Which property paths answer it lives here, not in the plugin."""

from typing import Any

from . import PLUGIN_VERSION, __version__, values
from .bridge import Bridge, BridgeError, foreign_team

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
    "morale_value": "Morale",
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
    result = bridge.get("/status") | {"cotrainer": __version__, "bridge_needed": PLUGIN_VERSION}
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
    } | ({"warning": warning} if (warning := foreign_team(human.get("Club.Name"), human.get("Team.Name"))) else {})


def squad(bridge: Bridge) -> dict[str, Any]:
    """Every player of the squad screen, marked with whether they count towards the first-team squad."""
    rows, unanswered = squad_rows(bridge, list(SQUAD_FIELDS.values()))
    players = []
    for source, raw in rows:
        player = {field: raw.get(name) for field, name in SQUAD_FIELDS.items()}
        player["condition"] = _or_none(player["condition"], -1)
        player["average_rating"] = values.rating(player["average_rating"])
        player["first_team_squad"] = source == "first_team"
        players.append(player)
    result: dict[str, Any] = {
        "count": len(players),
        "first_team_count": sum(player["first_team_squad"] for player in players),
        "players": players,
    }
    if unanswered:
        result["unanswered"] = unanswered
    return result


def squad_rows(
    bridge: Bridge, paths: list[str], extra: list[tuple[str, Any]] | None = None
) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, int]]:
    """Each player once, with the list they came from, and how many players the game left a property open for."""
    rows: dict[Any, tuple[str, dict[str, Any]]] = {}
    unanswered: dict[str, set[Any]] = {}
    for source, (path, contexts) in SQUAD_LISTS.items():
        params = [("root", "Human"), ("list", path), ("props", ",".join(paths)), ("contexts", True)]
        for item in bridge.get("/get", params + [("ctx", context) for context in contexts] + (extra or []))["items"]:
            key = item["values"].get("UniqueId", item["source"].get("index"))
            # Say what the game left open instead of passing silence off as "no value".
            for name in open_properties(item):
                unanswered.setdefault(name, set()).add(key)
            rows.setdefault(key, (source, item["values"]))
    return list(rows.values()), {name: len(keys) for name, keys in unanswered.items()}


def squad_player(bridge: Bridge, player_id: int, paths: list[str], extra: list[tuple[str, Any]] | None = None) -> dict[str, Any]:
    """The bridge's answer for one player of the squad."""
    error = None
    for path, contexts in SQUAD_LISTS.values():
        params = [("root", "Human"), ("base", f"{path}[UniqueId={player_id}]"), ("props", ",".join(paths)), ("contexts", True)]
        try:
            answer = bridge.get("/get", params + [("ctx", context) for context in contexts] + (extra or []))
        except BridgeError as failure:
            error = failure
            continue
        if answer["values"].get("UniqueId") == player_id:
            return answer
    raise BridgeError(f"No player {player_id} in the squad; fm_get_managed_squad lists the ids." + (f" ({error})" if error else ""))


def open_properties(answer: dict[str, Any]) -> list[str]:
    return [*answer.get("pending", []), *answer.get("errors", {})]


def _or_none(value: Any, placeholder: Any) -> Any:
    """The game's stand-in for "no value" as None, e.g. condition -1 for some injured players."""
    return None if value == placeholder else value


def _record(bridge: Bridge, root: str, paths: list[str]) -> dict[str, Any]:
    return bridge.get("/get", [("root", root), ("props", ",".join(paths)), ("contexts", True)])["values"]
