"""The tactic the user's team plays."""

import re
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
    "creative_freedom": "CreativeFreedom",
    "time_wasting": "TimeWasting",
    "set_pieces": "StoppageStrategy",
    "patience": "Patience",
    "long_shots": "ShotsFromDistance",
    "dribbling": "Dribbling",
    "supporting_runs": "SupportingRunsCombined",
    "progress_through": "ProgressThrough",
    "pass_reception": "PassReception",
    "build_up_strategy": "BuildUpStrategy",
    "goal_kicks": "GoalKicks",
    "goalkeeper_speed": "GoalkeeperDistributionSpeed",
    "goalkeeper_target": "GoalkeeperDistributionTarget",
    "tackling": "Tackling",
    "prevent_short_goalkeeper": "PreventGKShort",
    "opposing_crosses": "CrossEngagement",
}
_SLOTS = [path for number in (1, 2, 3) for path in (f"TacticSlot{number}Name", f"TacticSlot{number}Valid")]
SLOT_PLAYER = "PlayerFromTeamSelectionIndex"
_EFFECT = "TacticalEffectivenessForTacticSlot"
_EFFECTS = {
    "player_ability": "PlayerAbility", "player_buy_in": "PlayerBuyIn", "tactical_understanding": "TacticalUnderstanding",
    "next_match": "NextMatchInformation",
}
# These instruction groups are for the time without the ball, all others for the time with it.
_WITHOUT_BALL = {"TriggerPress", "Marking", "Tackling", "MarkingTarget"}


def managed_tactic(bridge: Bridge) -> dict[str, Any]:
    paths = ["CurrentTacticSlot", "MentalityString", "TacticalStyleDropdown", *_SLOTS, *INSTRUCTIONS.values()]
    tactic = bridge.get("/get", [*_TACTIC, ("props", ",".join(paths))])
    raw = tactic["values"]
    option_names = values.names(bridge, [raw[path] for path in INSTRUCTIONS.values() if raw.get(path)])
    phases = {in_possession: phase(bridge, in_possession) for in_possession in (True, False)}

    lineup = []
    for with_ball, without_ball in zip(phases[True][1], phases[False][1], strict=True):
        lineup.append({
            "id": with_ball.get(f"{SLOT_PLAYER}.UniqueId"),
            "name": with_ball.get(f"{SLOT_PLAYER}.Name"),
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


def player_instructions(bridge: Bridge) -> dict[str, Any]:
    """What each of the eleven is told beside their role. An instruction belongs to the place, not to the player."""
    # "PI_TAKE_MORE_RISKS" for 3
    options = {number: name.removeprefix("PI_").lower() for name, number in _enum(bridge, "FM.UI.PlayerInstruction").items()}
    groups = {number: name for name, number in _enum(bridge, "FM.UI.PlayerInstructionGrouping").items() if number >= 0}
    players, left_open = [], 0
    phases = {in_possession: phase(bridge, in_possession)[1] for in_possession in (True, False)}
    for index, (with_ball, without_ball) in enumerate(zip(phases[True], phases[False], strict=True)):
        told: dict[bool, list[dict[str, Any]]] = {}
        for in_possession in (True, False):
            rows = bridge.get("/get", [
                *_TACTIC, ("ctx", f"TeamSelectionIndex:{index}"), ("ctx", f"InPossession:{str(in_possession).lower()}"),
                ("each", "PlayerInstructionGroupID:0:16"), ("props", "SelectedPlayerInstruction,PlayerInstructionGroupIsLocked")])["items"]
            told[in_possession] = []
            for number, row in enumerate(rows):
                # A group is asked in its own phase only.
                if (groups.get(number) in _WITHOUT_BALL) == in_possession:
                    continue
                chosen = row["values"].get("SelectedPlayerInstruction")
                left_open += chosen is None
                if chosen:
                    told[in_possession].append({
                        "group": groups.get(number), "instruction": options.get(chosen, f"unknown ({chosen})"),
                        "set_by_role": row["values"].get("PlayerInstructionGroupIsLocked")})
        players.append({
            "id": with_ball.get(f"{SLOT_PLAYER}.UniqueId"),
            "name": with_ball.get(f"{SLOT_PLAYER}.Name"),
            "position_in_possession": values.position(with_ball.get("PositionValue")),
            "role_in_possession": values.role(bridge, with_ball.get("RoleValue"), True),
            "position_out_of_possession": values.position(without_ball.get("PositionValue")),
            "role_out_of_possession": values.role(bridge, without_ball.get("RoleValue"), False),
            "in_possession": told[True],
            "out_of_possession": told[False],
        })
    return {"players": players} | ({"unanswered": f"{left_open} instructions"} if left_open else {})


def recommended_styles(bridge: Bridge) -> list[str]:
    """The three styles the game itself recommends for the team, best first, by its English keys, e.g. "WingPlay"."""
    names = {number: name for name, number in _enum(bridge, "FM.UI.TacticalStyles").items()}
    found = bridge.get("/get", [*_TACTIC, ("props", "TopThreeRecommendedTacticalStyles")])["values"].get("TopThreeRecommendedTacticalStyles")
    return [names[number] for number in found or [] if number in names]


def _enum(bridge: Bridge, name: str) -> dict[str, int]:
    return bridge.get("/enums", [("types", name)])[name]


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


def bench(bridge: Bridge) -> dict[str, Any]:
    """The eleven and who sits on the bench, in the game's order."""
    eleven = phase(bridge, True)[1]
    seats = bridge.get("/get", [*_TACTIC, ("each", "TeamSelectionIndex:11:20"), (
        "props", f"{SLOT_PLAYER}.UniqueId,{SLOT_PLAYER}.Name")])["items"]

    def person(raw: dict[str, Any]) -> dict[str, Any]:
        return {"id": raw.get(f"{SLOT_PLAYER}.UniqueId"), "name": raw.get(f"{SLOT_PLAYER}.Name")}

    return {
        "eleven": [person(raw) | {"position": values.position(raw.get("PositionValue"))} for raw in eleven],
        # An empty seat stays open in the game's answer.
        "bench": [found for row in seats if (found := person(row["values"]))["id"]],
    }


def effectiveness(bridge: Bridge) -> dict[str, Any]:
    """The game's own rating of the first tactic slot, in per cent, with its advice."""
    parts = {name: f"{_EFFECT}.{path}" for name, path in _EFFECTS.items()}
    raw = bridge.get("/get", [*_TACTIC, ("ctx", "TacticIndex:0"), ("ctx", "TacticalEffectivenessComparisonPeriod:0"), (
        "props", ",".join([f"{_EFFECT}.OverallEffectiveness", *parts.values()]))])
    slot = bridge.get("/get", [*_TACTIC, ("props", "CurrentTacticSlot,TacticSlot1Name")])["values"]
    left = [*raw.get("pending", []), *raw.get("errors", {})]
    return {
        "tactic": slot.get("TacticSlot1Name"),
        "in_use": slot.get("CurrentTacticSlot") == 0,
        "overall": _simple(raw["values"].get(f"{_EFFECT}.OverallEffectiveness")),
        **{name: _simple(raw["values"].get(path)) for name, path in parts.items()},
    } | ({"unanswered": left} if left else {})


def _simple(raw: Any) -> Any:
    """The game's effectiveness records with plain numbers and names, without what only its screen needs."""
    if not isinstance(raw, dict):
        return raw
    if "MinValue" in raw and "MaxValue" in raw:
        return raw["MinValue"] if raw["MinValue"] == raw["MaxValue"] else [raw["MinValue"], raw["MaxValue"]]
    if "AdviceUiLink" in raw:
        # Type 0 says that there is no advice.
        return values.text(raw.get("Text")) if raw.get("Type") else None
    return {
        re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name).lower(): _simple(value) for name, value in raw.items()
        if "KeyFactor" not in name and not (isinstance(value, dict) and "$ref" in value) and not isinstance(value, list)}


def phase(bridge: Bridge, in_possession: bool) -> tuple[str | None, list[dict[str, Any]]]:
    """The formation and the raw values of its eleven places."""
    params = [*_TACTIC, ("ctx", f"InPossession:{str(in_possession).lower()}")]
    formation = bridge.get("/get", [*params, ("props", "FormationName")])["values"].get("FormationName")
    paths = [f"{SLOT_PLAYER}.UniqueId", f"{SLOT_PLAYER}.Name", "PositionValue", "RoleValue"]
    slots = bridge.get("/get", [*params, ("each", "TeamSelectionIndex:0:10"), ("props", ",".join(paths))])
    return formation, [item["values"] for item in slots["items"]]
