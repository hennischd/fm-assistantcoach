"""What the scouts know about the next opponent, and how the user's goals and those against came about."""

import re
from typing import Any

from . import values
from .bridge import Bridge, BridgeError
from .game import open_properties
from .reads import unchecked

_FIXTURE = "Team.NextFixture"
_REPORT = [("ref", "TeamRequestingReport:Team")]


def report(bridge: Bridge) -> dict[str, Any]:
    fixture = bridge.get("/get", [("root", "Human"), ("base", _FIXTURE), ("contexts", True), (
        "props", "HomeTeam.Name,AwayTeam.Name,FixtureDate,Competition.Name")])["values"]
    own = bridge.get("/get", [("root", "Human"), ("contexts", True), ("props", "Team.Name")])["values"].get("Team.Name")
    if fixture.get("HomeTeam.Name") is None:
        raise BridgeError("The game doesn't name a next match.")
    side = "AwayTeam" if fixture["HomeTeam.Name"] == own else "HomeTeam"
    if unchecked([("base", f"{_FIXTURE}.{side}"), ("props", "Name")]):
        raise BridgeError("The report on the next opponent can only be read when the user's team plays away.")
    place = [("root", "Human"), ("base", f"{_FIXTURE}.{side}"), *_REPORT]
    answer = bridge.get("/get", [*place, ("contexts", True), ("props", ",".join([
        "Name", "ScoutReportStrengths", "ScoutReportWeaknesses", "NextOppositionThreatLevelAssessment", "KeyPlayer.Name", "TeamReportProvider.Name",
        "ExpectedFormations"]))])
    expected = bridge.get("/get", [*place, ("ctx", "InPossession:true"), ("props", "TeamReportExpectedTactic,ExpectedTacticalStyle")])
    raw = answer["values"]
    tactic, style = expected["values"].get("TeamReportExpectedTactic") or {}, expected["values"].get("ExpectedTacticalStyle") or {}
    left = [*open_properties(answer), *open_properties(expected)]
    return {
        "opponent": raw.get("Name"),
        "date": fixture.get("FixtureDate"),
        "competition": fixture.get("Competition.Name"),
        "venue": "home" if side == "AwayTeam" else "away",
        "assessment": values.text(raw.get("NextOppositionThreatLevelAssessment")),
        "key_player": raw.get("KeyPlayer.Name"),
        "strengths": _sentences(raw.get("ScoutReportStrengths")),
        "weaknesses": _sentences(raw.get("ScoutReportWeaknesses")),
        "expected_formation": tactic.get("FormationType") if tactic.get("IsValid") else None,
        "expected_approach": values.text(tactic.get("TacticSummaryString")),
        "expected_style": values.text(style.get("TacticalStyleName")),
        "expected_style_means": values.text(style.get("TacticalStyleString")),
        "formations": _formations(raw.get("ExpectedFormations")),
        "report_by": raw.get("TeamReportProvider.Name"),
    } | ({"unanswered": left} if left else {})


def analysis(bridge: Bridge) -> dict[str, Any]:
    """The analysts' look at the user's goals, assists and formations. Friendlies are in it."""
    goals = {"scored": "GoalAnalysisScoring", "conceded": "GoalAnalysisConceding"}
    assists = {"scored": "AssistAnalysisScoring", "conceded": "AssistAnalysisConceding"}
    raw = bridge.get("/get", [("root", "Human"), ("base", "Team"), ("contexts", True), (
        "props", ",".join([*goals.values(), *assists.values(), "ExpectedFormations"]))])["values"]
    result: dict[str, Any] = {}
    for side in goals:
        goal, assist = raw.get(goals[side]) or {}, raw.get(assists[side]) or {}
        result[side] = {
            "by_minute": {_key(name.removesuffix("Minutes")): (part or {}).get("DisplayValue") for name, part in (goal.get("GoalTimes") or {}).items()},
            "from": {
                _key(name.removeprefix("Location")): part["SubjectStatValue"]
                for name, part in (goal.get("ShotLocationPitch") or {}).items() if (part or {}).get("SubjectStatValue")},
            "shot_types": _counts(goal.get("ShotTypeList")),
            "assists_from": {_key(name.removeprefix("AssistLocation")): count for name, count in (assist.get("AssistLocations") or {}).items() if count},
            "assist_types": _counts(assist.get("AssistTypeDataList")),
            "findings": [found for text in assist.get("SummaryStrings") or [] if (found := values.text(text))],
        }
    return result | {"formations": _formations(raw.get("ExpectedFormations"))}


def _formations(raw: dict[str, Any] | None) -> dict[str, Any]:
    def lines(group: str) -> dict[str, Any]:
        found = (raw or {}).get(group) or {}
        return {phase: [{
            "formation": item.get("FormationType"), "minutes": item.get("FormationUsedMinutes"), "share": round(item.get("FormationUsedPercentage") or 0, 1),
            "chances": item.get("ChancesCreated"), "minutes_per_chance": item.get("FormationChancesFrequency") or None,
        } for item in found.get(path) or []] for phase, path in (
            ("in_possession", "InPossessionFormations"), ("out_of_possession", "OutPossessionFormations"))}
    return {"used": lines("FormationsUsed"), "faced": lines("FormationsFaced")}


def _sentences(items: list[dict[str, Any]] | None) -> list[str]:
    return [text for item in items or [] if (text := values.text(item.get("ProConsLongString")))]


def _counts(items: list[dict[str, Any]] | None) -> dict[str, int]:
    return {item["DisplayValue"]: item["PropertyValue"] for item in items or [] if item.get("PropertyValue")}


def _key(name: str) -> str:
    """"OutsideBoxLeft" as "outside_box_left"."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()
