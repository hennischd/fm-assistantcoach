"""Which styles of play suit the user's eleven, and which players hold the tactic back in which area.

What each style asks of whom is adapted from Kaderkompass (github.com/grimmok/Kaderkompass, MIT, see NOTICE.md). These are
guide values, not the game's. The stars behind another role are the game's own. Nothing is changed in the game."""

from typing import Any

from . import lineup, profile, schedule, tactics
from .bridge import Bridge, BridgeError

_KEEPER, _CENTRE = {"GK"}, {"DC", "SW"}
_WIDE = {"DR", "DL", "WBR", "WBL", "MR", "ML", "AMR", "AML"}
_MIDFIELD = {"DM", "MC", "AMC"}
_ATTACK = {"AMC", "AMR", "AML", "ST"}
_STRIKER = {"ST"}
_OUTFIELD = _CENTRE | _WIDE | _MIDFIELD | _ATTACK
# For each style who needs what, by position in possession, as the game's numbers for the attributes. Each one asks something
# of every outfield player: a style that only counted its specialists would always look better than the others.
STYLES: dict[str, list[tuple[set[str], list[int]]]] = {
    "possession": [(_OUTFIELD, [18, 23, 22, 37, 29]), (_MIDFIELD, [28]), (_KEEPER, [5, 18, 23])],
    "vertical": [(_OUTFIELD, [18, 23, 22, 29]), (_MIDFIELD, [28]), (_ATTACK, [33, 39]), (_CENTRE, [37]), (_KEEPER, [5, 18])],
    "gegenpress": [(_OUTFIELD, [36, 43, 25, 39, 26]), (_ATTACK | _CENTRE, [42])],
    "counter": [(_OUTFIELD, [26, 34, 38, 36]), (_ATTACK, [42, 39, 33, 13]), (_MIDFIELD, [18, 28]), (_CENTRE, [14, 44])],
    "wings": [(_OUTFIELD, [18, 43, 35]), (_WIDE, [11, 42, 12]), (_STRIKER, [14, 45])],
    "direct": [(_OUTFIELD, [27, 36, 43]), (_STRIKER, [14, 44, 45]), (_MIDFIELD, [28, 18]), (_CENTRE, [14, 44]), (_KEEPER, [5])],
}
# Smaller differences between two averages mean nothing.
_CLEAR = 0.3
_SHOWN = 2
# What fewer players need is one player's value, not a strength or gap of the team.
_SHARED = 3
# A role is worth a hint if the game gives the player at least half a star more for it.
_BETTER_ROLE = 0.5


def style_check(bridge: Bridge) -> dict[str, Any]:
    tactic = tactics.managed_tactic(bridge)
    starters = schedule.starters_of(tactic["lineup"], profile.squad_attributes(bridge))
    current = _current(tactic["team_instructions"])
    rated = [_fit(style, starters) for style in STYLES]
    rated.sort(key=lambda item: (item["average"] is None, -(item["average"] or 0)))
    own = next((item["average"] for item in rated if item["style"] == current), None)
    best = rated[0]["average"]
    for item in rated:
        # Only the best and what is as good as it: a long list would be no advice.
        item["clearly_better"] = (own is not None and item["average"] is not None and round(item["average"] - own, 1) >= _CLEAR
                                  and round(best - item["average"], 1) < _CLEAR)

    return {
        "tactic": tactic["name"],
        "style_in_game": tactic["style"],
        "current": current,
        "recommended_by_game": _recommended(bridge),
        "rated_players": len(starters),
        "styles": rated,
        "areas": _weaknesses(bridge, tactic, starters),
    }


def _recommended(bridge: Bridge) -> list[str]:
    try:
        return tactics.recommended_styles(bridge)
    except BridgeError:  # a plugin built before this read was added refuses it
        return []


def _current(instructions: dict[str, str | None]) -> str | None:
    """The style of ours closest to the team instructions. The game's name for it follows the display language."""
    given = {name: option or "" for name, option in instructions.items()}
    pressing = any("Higher" in given.get(name, "") for name in ("line_of_engagement", "pressing"))
    quick, counter = "Higher" in given.get("tempo", ""), "Counter" in given.get("attacking_transition", "")
    if pressing and counter and "Counterpress" in given.get("defensive_transition", ""):
        return "gegenpress"
    if "Shorter" in given.get("passing", ""):
        return "vertical" if quick else "possession"
    if counter:
        return "counter"
    if "Direct" in given.get("passing", ""):
        return "direct"
    if "Wider" in given.get("width", ""):
        return "wings"
    return "gegenpress" if pressing else None


def _fit(style: str, starters: list[dict[str, Any]]) -> dict[str, Any]:
    """The average of what the style asks for, each player counting the same, and what stands out in it."""
    players, by_attribute = [], {}
    for starter in starters:
        numbers = [number for positions, asked in STYLES[style] if starter["position_in_possession"] in positions for number in asked]
        found = [number for number in dict.fromkeys(numbers) if number in starter["values"]]
        if found:
            players.append((schedule.mean([starter], found), starter))
        for number in found:
            by_attribute.setdefault(number, []).append((starter["values"][number], starter["names"].get(number)))
    attributes = sorted((
        {"attribute_id": number, "name": rated[0][1], "average": round(sum(value for value, _ in rated) / len(rated), 1)}
        for number, rated in by_attribute.items() if len(rated) >= _SHARED), key=lambda item: -item["average"])
    players.sort(key=lambda item: item[0])
    return {
        "style": style,
        "average": round(sum(average for average, _ in players) / len(players), 1) if players else None,
        "strengths": attributes[:_SHOWN],
        "gaps": attributes[_SHOWN:][::-1][:_SHOWN],
        "fits_least": [
            {"id": starter["id"], "name": starter["name"], "average": round(average, 1)} for average, starter in players[:_SHOWN]],
    }


def _weaknesses(bridge: Bridge, tactic: dict[str, Any], starters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The areas of the tactic where the eleven's attributes fall behind, the weakest first, with what could help."""
    pressing = schedule.presses(tactic["team_instructions"])
    areas = schedule.weigh(schedule.rated(starters), "average")
    learned = schedule.learned(bridge)
    slots = {slot["id"]: slot for slot in tactic["lineup"]}
    raw = {in_possession: {item.get(f"{tactics.SLOT_PLAYER}.UniqueId"): item for item in tactics.phase(bridge, in_possession)[1]}
           for in_possession in (True, False)}
    tables: dict[tuple[int, bool], tuple[dict[Any, dict[Any, Any]], dict[Any, str]]] = {}

    def better_role(player: int, in_possession: bool) -> dict[str, Any] | None:
        slot = raw[in_possession].get(player)
        if not slot or not (place := lineup.position_of(slot)):
            return None
        if (place, in_possession) not in tables:
            rows = lineup.role_rows(bridge, place, in_possession)
            tables[place, in_possession] = lineup.role_stars(rows), {
                role.get("TacticsRoleID"): role.get("TacticsRoleName") for row in rows for role in row["values"].get(lineup.ROLES) or []}
        stars, names = tables[place, in_possession]
        rated = {role: sum(found) / 2 for role, found in stars.get(player, {}).items() if names.get(role) and found}
        now = rated.get(slot.get("RoleValue"))
        if now is None:
            return None
        best = max(rated, key=rated.__getitem__)
        if rated[best] < now + _BETTER_ROLE:
            return None
        return {"role": names[best], "stars": rated[best], "stars_now": now}

    found = []
    for area in areas:
        if not area.pop("weak"):
            continue
        phase = schedule.AREAS[area["session"]][0]
        players = [player | {
            "position": slots[player["id"]][f"position_{phase}"], "role": slots[player["id"]][f"role_{phase}"],
            "better_role": better_role(player["id"], phase == "in_possession"),
        } for player in area["held_back_by"]]
        found.append(area | {
            "phase": phase, "learned": learned.get(area["session"]), "held_back_by": players,
            "hardly_used": not pressing and area["session"] in schedule.PRESSING})
    return found
