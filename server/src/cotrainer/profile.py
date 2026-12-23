"""What to look for in the game's player search to strengthen a place of the user's tactic.

Which attributes matter for a role is what the game marks on a player's profile. That was read once from the game and comes
along in ROLES_FILE, because it is slow and the same for everyone. A file of that name in the user's folder goes first.
The lowest values are the co-trainer's own guide values: as good as the user's best players for the place. The search
itself is left to the user."""

import json
import math
from pathlib import Path
from statistics import median
from typing import Any

from . import condition, history, lineup, tactics, values
from .bridge import Bridge
from .game import squad_player, squad_rows

# {"in_possession": {role: {"key": [numbers], "useful": [numbers]}}, "out_of_possession": {...}}, with the roles named
# as in managed_tactic() and the game's numbers for the attributes, because their names follow the game's language.
ROLES_FILE = "role-attributes-ids.json"
_PHASES = ("in_possession", "out_of_possession")
# The plain role of each position, the same in both phases, for players without a place in the tactic.
_PLAIN = {
    "GK": "Goalkeeper", "SW": "CentreBack", "DC": "CentreBack", "DR": "FullBack", "DL": "FullBack", "WBR": "WingBack", "WBL": "WingBack",
    "DM": "DefensiveMidfielder", "MC": "CentralMidfielder", "MR": "WideMidfielder", "ML": "WideMidfielder",
    "AMC": "AttackingMidfielder", "AMR": "Winger", "AML": "Winger", "ST": "CentreForward",
}
_TRAINED = "PlayerTraining.TrainingPosition.Position"
# How many of the user's own players set the level, and how far a merely useful attribute may lie below them.
_EXAMPLES, _USEFUL_BELOW = 3, 2
# All floors at once hardly leave anyone, so the search should ask for most of them.
_SHARE = 0.75


def search_profiles(bridge: Bridge, tactic: dict[str, Any] | None = None, suited: dict[str, Any] | None = None) -> dict[str, Any]:
    """tactic and suited save reading managed_tactic() and suitability() again."""
    tactic, roles = tactic or tactics.managed_tactic(bridge), role_marks()
    missing = {phase: sorted({slot[f"role_{phase}"] for slot in tactic["lineup"] if slot[f"role_{phase}"]} - roles[phase].keys())
               for phase in _PHASES}
    known = [slot for slot in tactic["lineup"] if all(slot[f"role_{phase}"] in roles[phase] for phase in _PHASES)]
    result: dict[str, Any] = {"profiles": [], "missing_roles": {phase: names for phase, names in missing.items() if names}}
    if not known:
        return result
    attributes = squad_attributes(bridge)
    names = {number: name for player in attributes.values() for number, name in player["names"].items()}
    slots = (suited or lineup.suitability(bridge))["slots"]
    for index, (slot, players) in enumerate(zip(tactic["lineup"], slots, strict=True)):
        if slot in known:
            result["profiles"].append({"place": index} | _profile(slot, players["players"], roles, attributes, names))
    return result


def important(bridge: Bridge, player_id: int) -> dict[str, Any]:
    """The attributes that matter for a player: for his place in the tactic, or else for the position he trains."""
    slot = next((slot for slot in tactics.managed_tactic(bridge)["lineup"] if slot["id"] == player_id), None)
    if slot:
        place = {phase: slot[f"position_{phase}"] for phase in _PHASES}
    else:
        trained = values.position(squad_player(bridge, player_id, ["UniqueId", _TRAINED])["values"].get(_TRAINED))
        place = dict.fromkeys(_PHASES, trained)
    roles, marks = role_marks(), {}
    for phase in _PHASES:
        plain = _PLAIN.get((place[phase] or "").split(" ")[0])
        marks[phase] = roles[phase].get(slot and slot[f"role_{phase}"]) or roles[phase].get(plain) or {"key": [], "useful": []}
    key, useful = ({number for phase in _PHASES for number in marks[phase][kind]} for kind in ("key", "useful"))
    return {"position": place["in_possession"], "in_lineup": slot is not None, "key": sorted(key), "useful": sorted(useful - key)}


def _profile(
    slot: dict[str, Any], suited: list[dict[str, Any]], roles: dict[str, Any], attributes: dict[Any, dict[str, Any]],
    names: dict[int, str],
) -> dict[str, Any]:
    wanted: dict[int, dict[str, Any]] = {}
    for phase in _PHASES:
        marks = roles[phase][slot[f"role_{phase}"]]
        for number in [*marks["key"], *marks["useful"]]:
            entry = wanted.setdefault(number, {"key": False, "phases": []})
            entry["key"] |= number in marks["key"]
            entry["phases"].append(phase)

    rated = [(stars, player["id"]) for player in suited if player["id"] in attributes and (stars := _stars(player)) is not None]
    examples = [attributes[player] for _, player in sorted(rated, key=lambda item: -item[0])[:_EXAMPLES]]
    found = []
    for number, entry in wanted.items():
        # A range where the scouts aren't sure is no number to go by.
        values = [value for example in examples if isinstance(value := example["values"].get(number), int)]
        level = math.floor(median(values)) - (0 if entry["key"] else _USEFUL_BELOW) if values else None
        found.append({"attribute_id": number, "name": names.get(number), "floor": level and max(level, 1),
                      "importance": "key" if entry["key"] else "useful", "phases": entry["phases"]})
    found.sort(key=lambda item: (item["importance"] != "key", -len(item["phases"]), item["name"] or ""))
    keys = sum(item["importance"] == "key" for item in found)
    return {
        **{field: slot[field] for phase in _PHASES for field in (f"position_{phase}", f"role_{phase}")},
        "player": slot["name"],
        "based_on": [example["name"] for example in examples],
        "attributes": found,
        "match_at_least": math.ceil(keys * _SHARE),
    }


def _stars(player: dict[str, Any]) -> float | None:
    """The mean of both phases, for players who suit the place in both."""
    ranges = [player["stars_in_possession"], player["stars_out_of_possession"]]
    return None if None in ranges else sum(map(sum, ranges)) / 4


def squad_attributes(bridge: Bridge) -> dict[Any, dict[str, Any]]:
    paths = ["UniqueId", "Name", condition.IS_KEEPER, *condition.ATTRIBUTE_PATHS]
    rows, _ = squad_rows(bridge, paths, condition.ATTRIBUTE_CONTEXTS)
    players = {}
    for _, raw in rows:
        shown = [condition.attribute(item) for path in condition.attribute_groups(raw).values() for item in raw.get(path) or []]
        players[raw.get("UniqueId")] = {
            "name": raw.get("Name"),
            "names": {item["attribute_id"]: item["name"] for item in shown},
            "values": {item["attribute_id"]: item["value"] for item in shown}}
    return players


def role_marks() -> dict[str, Any]:
    """What the game marks for each role: phase -> role -> the numbers of its key and useful attributes."""
    own = history.folder() / ROLES_FILE
    stored = json.loads((own if own.exists() else Path(__file__).with_name(ROLES_FILE)).read_text(encoding="utf-8"))
    return {phase: stored.get(phase, {}) for phase in _PHASES}
