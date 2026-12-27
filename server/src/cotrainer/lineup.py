"""How well each player of the squad suits the places of the user's tactic, as the game's own stars show it."""

import time
from typing import Any

from . import tactics
from .bridge import Bridge
from .game import squad_rows

# A player's roles at a position with their stars, as on the player's profile. Left out if they can't play there.
ROLES = "PositionalAbilitiesRoleTable"
# The coaches' stars for what a player can do now and could one day.
NOW, LATER = "CoachCurrentAbilityStarRange", "CoachPotentialAbilityStarRange"
# Right after the start the game answers "no rating" for stars it only then works out. How long to wait before asking again, in seconds.
PAUSE = 1.0
_POSITION_BITS = (1 << 15) - 1


def suitability(bridge: Bridge) -> dict[str, Any]:
    """Stars from 0 to 5 per place of managed_tactic()["lineup"] and player, None where the game shows none, usually
    because the player can't play there. 0 means youth team level."""
    phases = {in_possession: tactics.phase(bridge, in_possession)[1] for in_possession in (True, False)}
    # Several places share a position, so each is read once: position and phase -> player -> role -> stars.
    tables = {
        (position, in_possession): _table(bridge, position, in_possession)
        for in_possession, slots in phases.items() for position in dict.fromkeys(map(position_of, slots)) if position}

    # The game can say "no rating" for one it hasn't worked out yet, so where a needed one is missing it's asked again.
    for in_possession, slots in phases.items():
        wanted = {(position_of(slot), slot.get("RoleValue")) for slot in slots}
        for position in dict.fromkeys(position for position, _ in wanted if position):
            table = tables[position, in_possession]
            roles = [role for place, role in wanted if place == position]
            if any(role in stars and stars[role] is None for stars in table.values() for role in roles):
                tables[position, in_possession] = _table(bridge, position, in_possession)

    players = [raw.get("UniqueId") for _, raw in squad_rows(bridge, ["UniqueId"])[0]]
    slots = []
    for with_ball, without_ball in zip(phases[True], phases[False], strict=True):
        slots.append({"players": [
            {
                "id": player,
                "stars_in_possession": _stars(tables, with_ball, True, player),
                "stars_out_of_possession": _stars(tables, without_ball, False, player),
            } for player in players]})
    return {"slots": slots}


def with_stars(bridge: Bridge, source: list[tuple[str, Any]], rows: list[dict[str, Any]], wanted: set[Any] | None = None) -> list[dict[str, Any]]:
    """The values of players read from source, with NOW and LATER asked once more where the game had no rating for them yet."""
    open_ones = [raw for raw in rows if (wanted is None or raw.get("UniqueId") in wanted) and None in (stars_of(raw.get(NOW)), stars_of(raw.get(LATER)))]
    if open_ones:
        time.sleep(PAUSE)
        again = {row["values"].get("UniqueId"): row["values"] for row in bridge.get("/get", [*source, ("props", f"UniqueId,{NOW},{LATER}")])["items"]}
        for raw in open_ones:
            raw.update({name: again.get(raw.get("UniqueId"), {}).get(name, raw.get(name)) for name in (NOW, LATER)})
    return rows


def position_of(slot: dict[str, Any]) -> int:
    """The position without the bits for left and right of the centre, which role tables don't know."""
    return (slot.get("PositionValue") or 0) & _POSITION_BITS


def _table(bridge: Bridge, position: int, in_possession: bool) -> dict[Any, dict[Any, list[float]]]:
    return role_stars(role_rows(bridge, position, in_possession))


def role_rows(bridge: Bridge, position: int, in_possession: bool) -> list[dict[str, Any]]:
    contexts = [("ctx", f"PositionMask:u:{position}"), ("ctx", f"InPossession:{str(in_possession).lower()}")]
    rows, _ = squad_rows(bridge, ["UniqueId", ROLES], contexts)
    return [{"values": raw} for _, raw in rows]


def role_stars(rows: list[dict[str, Any]]) -> dict[Any, dict[Any, list[float] | None]]:
    """Player -> role -> stars, from rows with UniqueId and ROLES."""
    return {
        row["values"].get("UniqueId"): {
            role.get("TacticsRoleID"): stars_of(role.get("CurrentAbilityStars")) for role in row["values"].get(ROLES) or []}
        for row in rows}


def middle(stars: dict[str, Any] | None) -> float | None:
    """One number for what the game shows as a range while the scouts aren't sure."""
    found = stars_of(stars)
    return sum(found) / 2 if found else None


def _stars(tables: dict[Any, Any], slot: dict[str, Any], in_possession: bool, player: Any) -> list[float] | None:
    return tables.get((position_of(slot), in_possession), {}).get(player, {}).get(slot.get("RoleValue"))


def stars_of(stars: dict[str, Any] | None) -> list[float] | None:
    """The game counts 11 to 20 for half a star to five. 1 to 10 are youth team stars, shown here as 0: below first-team
    level. -1 stands for no rating."""
    low, high = (stars or {}).get("MinValue"), (stars or {}).get("MaxValue")
    return None if low is None or high is None or low < 0 or high < 0 else [max(low - 10, 0) / 2, max(high - 10, 0) / 2]
