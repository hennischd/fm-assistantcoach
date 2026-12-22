"""The tactic the user's team plays."""

from typing import Any

from . import values
from .bridge import Bridge

# The game wants "Boolean" with every read of the tactic; its own screens pass true.
_TACTIC = [("root", "Human"), ("base", "Team.Tactic"), ("ctx", "Boolean:true"), ("contexts", True)]

INSTRUCTIONS = {
    "tempo": "Tempo",
    "width": "TacticWidth",
    "passing": "PassingDirectness",
    "crossing": "CrossingStyle",
    "defensive_line": "DefensiveLine",
    "defensive_line_behaviour": "DefensiveLineBehaviour",
    "line_of_engagement": "LineOfEngagement",
    "pressing": "PressingTrigger",
    "pressing_trap": "PressingTrap",
    "attacking_transition": "AttackingTransition",
    "defensive_transition": "DefensiveTransition",
}
_SLOTS = [path for number in (1, 2, 3) for path in (f"TacticSlot{number}Name", f"TacticSlot{number}Valid")]
_SLOT_PLAYER = "PlayerFromTeamSelectionIndex"


def managed_tactic(bridge: Bridge) -> dict[str, Any]:
    paths = ["CurrentTacticSlot", "MentalityString", "TacticalStyleDropdown", *_SLOTS, *INSTRUCTIONS.values()]
    tactic = bridge.get("/get", [*_TACTIC, ("props", ",".join(paths))])
    raw = tactic["values"]
    option_names = values.names(bridge, [raw[path] for path in INSTRUCTIONS.values() if raw.get(path)])
    phases = {in_possession: phase(bridge, in_possession) for in_possession in (True, False)}

    lineup = []
    for with_ball, without_ball in zip(phases[True][1], phases[False][1], strict=True):
        lineup.append({
            "id": with_ball.get(f"{_SLOT_PLAYER}.UniqueId"),
            "name": with_ball.get(f"{_SLOT_PLAYER}.Name"),
            "position_in_possession": values.position(with_ball.get("PositionValue")),
            "role_in_possession": values.role(bridge, with_ball.get("RoleValue"), True),
            "position_out_of_possession": values.position(without_ball.get("PositionValue")),
            "role_out_of_possession": values.role(bridge, without_ball.get("RoleValue"), False),
        })

    current = raw.get("CurrentTacticSlot")
    result: dict[str, Any] = {
        "name": raw.get(f"TacticSlot{current + 1}Name") if current is not None else None,
        "other_tactics": [raw.get(f"TacticSlot{n}Name") for n in (1, 2, 3) if raw.get(f"TacticSlot{n}Valid") and n - 1 != current],
        "mentality": raw.get("MentalityString"),
        "style": (raw.get("TacticalStyleDropdown") or {}).get("DisplayValue"),
        "formation_in_possession": phases[True][0],
        "formation_out_of_possession": phases[False][0],
        "team_instructions": {field: option_names.get(raw.get(path)) for field, path in INSTRUCTIONS.items()},
        "lineup": lineup,
    }
    if tactic.get("pending"):
        result["unanswered"] = tactic["pending"]
    return result


def penalty_takers(bridge: Bridge) -> dict[str, Any]:
    place = "Team.Tactic.SetPiece"
    context = [("root", "Human"), ("ctx", "Boolean:true"), ("contexts", True)]
    chosen = bridge.get("/get", [*context, ("base", place), (
        "props", "PrimaryPenaltyTaker.Name,SetPieceResponsibilites.SetPieceTakersResponsibilityPerson.Name")])["values"]
    takers = bridge.get("/get", [*context, ("list", f"{place}.SetPiecePenaltyTakersList"), ("props", "Index,Player.Name")])["items"]
    return {
        "first": chosen.get("PrimaryPenaltyTaker.Name"),
        "order": [row["values"].get("Player.Name") for row in sorted(takers, key=lambda row: row["values"].get("Index") or 0)],
        "chosen_by": chosen.get("SetPieceResponsibilites.SetPieceTakersResponsibilityPerson.Name"),
    }


def phase(bridge: Bridge, in_possession: bool) -> tuple[str | None, list[dict[str, Any]]]:
    """The formation and the raw values of its eleven places."""
    params = [*_TACTIC, ("ctx", f"InPossession:{str(in_possession).lower()}")]
    formation = bridge.get("/get", [*params, ("props", "FormationName")])["values"].get("FormationName")
    paths = [f"{_SLOT_PLAYER}.UniqueId", f"{_SLOT_PLAYER}.Name", "PositionValue", "RoleValue"]
    slots = bridge.get("/get", [*params, ("each", "TeamSelectionIndex:0:10"), ("props", ",".join(paths))])
    return formation, [item["values"] for item in slots["items"]]
