"""The club's staff, with the numbers to compare them."""

from collections import Counter
from typing import Any

from . import values
from .bridge import Bridge
from .game import open_properties

ATTRIBUTES = {
    "adaptability": "Adaptability", "analysing_data": "AnalysingData", "attacking": "Attacking", "authority": "Authority",
    "defending": "Defending", "determination": "Determination", "fitness": "CoachingFitness",
    "goalkeeping": "GoalkeepingCoaching", "judging_ability": "JudgingPlayerAbility",
    "judging_potential": "JudgingPlayerPotential", "judging_staff": "JudgingStaffAbility", "motivating": "Motivating",
    "negotiating": "Negotiating", "people_management": "PeopleManagement", "physiotherapy": "Physiotherapy",
    "possession": "Possession", "set_pieces": "SetPieces", "sports_science": "SportsScience", "tactical": "Tactical",
    "tactical_knowledge": "TacticalKnowledge", "technical": "Technical", "working_with_youngsters": "WorkingWithYoungster",
}
_FIELDS = {
    "id": "UniqueId",
    "name": "Name",
    "age": "Age",
    "job": "JobString",
    "team": "ContextJobTeamTypeString",
    "club": "Club.Name",
    "badges": "CoachingBadges",
    "coaching_style": "CoachingStyleString",
    "best_coaching_area": "BestTrainingCoachingCategoryName",
    "contract_ends": "FullContract.EndDate",
    "wage": "FullContract.Wage",
}
_DEPARTMENTS = {"coaching": "StaffCoachingSubGroup", "recruitment": "StaffRecruitmentSubGroup", "medical": "StaffMedicalSubGroup"}


def club_staff(bridge: Bridge) -> dict[str, Any]:
    paths = [f"{group}.{name}" for group in _DEPARTMENTS.values() for name in ("Count", "MaxValue", "LongString")]
    counts = bridge.get("/get", [("root", "Human"), ("base", "Team"), ("props", ",".join(paths)), ("contexts", True)])
    departments = {
        name: {
            "count": counts["values"].get(f"{group}.Count"),
            "allowed": counts["values"].get(f"{group}.MaxValue"),
            "vacancies": values.text(counts["values"].get(f"{group}.LongString")),
        } for name, group in _DEPARTMENTS.items()}
    people = _people(bridge)
    if open_properties(counts):
        people["unanswered"] = people.get("unanswered", {}) | {name: 1 for name in open_properties(counts)}
    return {"departments": departments} | people


def _people(bridge: Bridge) -> dict[str, Any]:
    wanted = [*_FIELDS.values(), *(f"{name}Attribute" for name in ATTRIBUTES.values())]
    params = [("root", "Human"), ("list", "Team.StaffAllList"), ("contexts", True), ("props", ",".join(wanted))]
    items = bridge.get("/get", params)["items"]
    result: dict[str, Any] = {"count": len(items), "staff": [_person(item["values"]) for item in items]}
    unanswered = Counter(name for item in items for name in open_properties(item))
    if unanswered:
        result["unanswered"] = dict(unanswered)
    return result


def _person(raw: dict[str, Any]) -> dict[str, Any]:
    person = {field: raw.get(path) for field, path in _FIELDS.items()}
    person["badges"] = _shown(person["badges"], "BadgeString")
    person["wage"] = _shown(person["wage"], "DisplayValue")
    person = {field: values.text(value) if isinstance(value, str) else value for field, value in person.items()}
    person["attributes"] = {
        # Attributes start at 1: 0 is the game's "no value", not a bad one.
        field: (raw.get(f"{path}Attribute") or {}).get("PropertyValue") or None for field, path in ATTRIBUTES.items()}
    return person


def _shown(value: Any, ending: str) -> str | None:
    """The text in one of the game's records, whose key ends the same way everywhere."""
    if not isinstance(value, dict):
        return value
    return next((text for key, text in value.items() if key.endswith(ending) and isinstance(text, str)), None)
