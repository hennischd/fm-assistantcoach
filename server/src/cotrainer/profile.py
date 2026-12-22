"""What to look for in the game's player search to strengthen a place of the user's tactic.

Which attributes matter for a role is what the game marks on a player's profile. That is read once and kept in the user's
folder (ROLES_FILE), because it is slow and the same for every player. The lowest values are the co-trainer's own guide
values: as good as the user's best players for the place. The search itself is left to the user."""

import json
import math
from statistics import median
from typing import Any

from . import condition, history, lineup, tactics
from .bridge import Bridge
from .game import squad_rows

# {"in_possession": {role: {"key": [numbers], "useful": [numbers]}}, "out_of_possession": {...}}, with the roles named
# as in managed_tactic() and the game's numbers for the attributes, because their names follow the game's language.
ROLES_FILE = "role-attributes-ids.json"
_PHASES = ("in_possession", "out_of_possession")
# How many of the user's own players set the level, and how far a merely useful attribute may lie below them.
_EXAMPLES, _USEFUL_BELOW = 3, 2
# All floors at once hardly leave anyone, so the search should ask for most of them.
_SHARE = 0.75


def search_profiles(bridge: Bridge, tactic: dict[str, Any] | None = None, suited: dict[str, Any] | None = None) -> dict[str, Any]:
    """tactic and suited save reading managed_tactic() and suitability() again."""
    tactic, roles = tactic or tactics.managed_tactic(bridge), _roles()
    missing = {phase: sorted({slot[f"role_{phase}"] for slot in tactic["lineup"] if slot[f"role_{phase}"]} - roles[phase].keys())
               for phase in _PHASES}
    known = [slot for slot in tactic["lineup"] if all(slot[f"role_{phase}"] in roles[phase] for phase in _PHASES)]
    result: dict[str, Any] = {"profiles": [], "missing_roles": {phase: names for phase, names in missing.items() if names}}
    if not known:
        return result
    attributes = _attributes(bridge)
    names = {number: name for player in attributes.values() for number, name in player["names"].items()}
    slots = (suited or lineup.suitability(bridge))["slots"]
    for index, (slot, players) in enumerate(zip(tactic["lineup"], slots, strict=True)):
        if slot in known:
            result["profiles"].append({"place": index} | _profile(slot, players["players"], roles, attributes, names))
    return result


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


def _attributes(bridge: Bridge) -> dict[Any, dict[str, Any]]:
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


def _roles() -> dict[str, Any]:
    path = history.folder() / ROLES_FILE
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {phase: stored.get(phase, {}) for phase in _PHASES}
