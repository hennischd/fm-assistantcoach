"""Who should play and where the squad is thin. Rules of thumb on what the game shows the manager, no AI."""

from typing import Any

from . import condition, game, lineup, tactics
from .bridge import Bridge

# A change has to promise at least this much, in stars, or it's noise.
WORTH_A_CHANGE = 0.5
# How far behind the best a player may be and still count as cover for a position.
GOOD_ENOUGH = 1.0

Places, Players = list[dict[str, Any]], dict[int, dict[str, Any]]


def planning(bridge: Bridge) -> dict[str, Any]:
    """Both answers at once: reading the stars takes the game a while."""
    places, players = _read(bridge)
    return {"places": _suggestions(places, players), "positions": _depth(places, players)}


def _suggestions(places: Places, players: Players) -> list[dict[str, Any]]:
    """For each place in the eleven: who holds it, whether they can play, and who from outside the eleven would do better."""
    starters = {place["player_id"] for place in places}
    result = []
    for place in places:
        current = _option(players.get(place["player_id"]), place)
        available = current is not None and players[place["player_id"]]["available"]
        bar = current["score"] + WORTH_A_CHANGE if available and current["score"] is not None else None
        options = [
            _option(player, place) for player_id, player in players.items()
            if player_id not in starters and player["available"]]
        better = [option for option in options if option["score"] is not None and (bar is None or option["score"] >= bar)]
        # Without a value for the holder nobody can be called better than them.
        if available and bar is None:
            better = []
        result.append({
            "position": place["position"],
            "current": current,
            "current_available": available,
            "better": sorted(better, key=lambda option: -option["score"])[:3],
        })
    return result


def _depth(places: Places, players: Players) -> list[dict[str, Any]]:
    """For each position of the tactic: how many players are good enough for it, against two for each place."""
    positions: dict[str, list[dict[str, Any]]] = {}
    for place in places:
        positions.setdefault((place["position"] or "").split(" ")[0], []).append(place)

    result = []
    for position, group in positions.items():
        options = []
        for player in players.values():
            if player["loaned_out"]:
                continue
            rated = [option for place in group if (option := _option(player, place))["stars"] is not None]
            if rated:
                options.append(max(rated, key=lambda option: option["stars"]) | {
                    "injured": player["injured"], "borrowed": player["borrowed"], "age": player["age"]})
        options.sort(key=lambda option: -option["stars"])
        # Measured against the last of those who would start here, not against one outstanding player.
        bar = options[min(len(group), len(options)) - 1]["stars"] - GOOD_ENOUGH if options else 0
        covered = [option for option in options if option["stars"] >= bar and option["stars"] > 0]
        result.append({
            "position": position or None, "places": len(group), "wanted": 2 * len(group), "players": covered,
            "staying": sum(not option["borrowed"] for option in covered)})
    return result


def _read(bridge: Bridge) -> tuple[Places, Players]:
    club = game.status(bridge).get("club")
    eleven = tactics.managed_tactic(bridge)["lineup"]
    slots = lineup.suitability(bridge)["slots"]
    places = [
        {"player_id": holder["id"], "position": holder["position_in_possession"], "stars": {row["id"]: _stars(row) for row in slot["players"]}}
        for holder, slot in zip(eleven, slots, strict=True)]
    states = {state["id"]: state for state in condition.squad_condition(bridge)["players"]}
    players = {}
    for player in game.squad(bridge)["players"]:
        state = states.get(player["id"], {})
        loaned_out = bool(player["on_loan"] and player["contract_club"] == club)
        injured = bool(player["injured"] or state.get("injury"))
        players[player["id"]] = {
            **{field: player[field] for field in ("id", "name", "age", "condition", "sharpness", "average_rating", "morale", "morale_value")},
            "loaned_out": loaned_out,
            "borrowed": bool(player["on_loan"] and not loaned_out),
            "injured": injured,
            "available": not (loaned_out or injured or state.get("bans")),
        }
    return places, players


def _stars(row: dict[str, Any]) -> float | None:
    """The middle of what the game shows, over the phases it shows."""
    ranges = [row[field] for field in ("stars_in_possession", "stars_out_of_possession") if row.get(field)]
    return sum(sum(bounds) / len(bounds) for bounds in ranges) / len(ranges) if ranges else None


def _option(player: dict[str, Any] | None, place: dict[str, Any]) -> dict[str, Any] | None:
    if player is None:
        return None
    stars = place["stars"].get(player["id"])
    fields = ("id", "name", "condition", "sharpness", "average_rating", "morale", "morale_value")
    return {
        **{field: player[field] for field in fields},
        "stars": None if stars is None else round(stars, 2),
        "score": None if stars is None else round(stars + _shape(player), 2),
    }


def _shape(player: dict[str, Any]) -> float:
    """What today's shape is worth in stars."""
    fresh = -max(0, 90 - player["condition"]) / 20 if player["condition"] is not None else 0
    sharp = -max(0, 80 - player["sharpness"]) / 40 if player["sharpness"] is not None else 0
    form = max(-0.4, min(0.4, (player["average_rating"] - 6.8) / 2)) if player["average_rating"] else 0
    mood = (player["morale_value"] - 10) / 40 if player["morale_value"] else 0
    return fresh + sharp + form + mood
