"""The club's staff, with the numbers to compare them."""

import time
from collections import Counter
from collections.abc import Iterable
from typing import Any

from . import values
from .bridge import Bridge, BridgeError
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

# The game's numbers for the jobs its key attributes are marked for, with a name for those nobody at the club has.
MANAGER = 16
JOBS = {
    MANAGER: "Manager", 20: "Assistant Manager", 2: "Coach", 34: "Goalkeeping Coach", 26: "Fitness Coach", 22: "Set Piece Coach",
    64: "Head of Youth Development", 86: "Loan Manager", 10: "Director of Football", 88: "Technical Director",
    44: "Chief Scout", 14: "Scout", 62: "Head Performance Analyst", 60: "Performance Analyst", 58: "Recruitment Analyst",
    50: "Head Physio", 12: "Physio", 40: "Head of Sports Science", 48: "Sports Scientist",
}
# The words the game shows for a staff attribute, by the highest number each stands for. Seen without exception in 21,000
# values of 967 people, in German: Ungeeignet, Mäßig, Passabel, Durchschnitt, Gut, Sehr gut, Herausragend, Elite.
LEVELS = {3: "unsuited", 6: "poor", 9: "fair", 11: "average", 14: "good", 17: "very_good", 19: "outstanding", 20: "elite"}
_ATTRIBUTE_GROUPS = [
    "AttributesCoaching", "AttributesCoachingMental", "AttributesCoachingKnowledge", "AttributesMedical", "AttributesScouting"]
_KEY = 2
# The staff search on the game's screen, and how many people one read of it takes.
_SEARCH, _PAGE = "HumanPersonSearch.PersonList", 200
# Whether the user may offer them a contract. It doesn't say whether they'd want to come.
_CAN_SIGN = "CanBeOfferedContract"
# After loading a save the list holds 100 people until the game has filled it, 13 seconds later at the latest when seen.
_UNFILLED, _WAIT, _TRIES = 100, 3, 12


def club_staff(bridge: Bridge) -> dict[str, Any]:
    paths = [f"{group}.{name}" for group in _DEPARTMENTS.values() for name in ("Count", "MaxValue", "LongString")]
    counts = bridge.get("/get", [("root", "Human"), ("base", "Team"), ("props", ",".join(paths)), ("contexts", True)])
    departments = {
        name: {
            "count": counts["values"].get(f"{group}.Count"),
            "allowed": counts["values"].get(f"{group}.MaxValue"),
            "vacancies": values.text(counts["values"].get(f"{group}.LongString")),
        } for name, group in _DEPARTMENTS.items()}
    everyone = people(bridge)
    if open_properties(counts):
        everyone["unanswered"] = everyone.get("unanswered", {}) | {name: 1 for name in open_properties(counts)}
    return {"departments": departments} | everyone


def key_attributes(bridge: Bridge) -> dict[str, Any]:
    """The attributes the game marks as key for each job, which are the same whoever is asked about."""
    params = [("root", "Human"), ("list", "Team.StaffAllList"), ("contexts", True)]
    jobholders = bridge.get("/get", [*params, ("props", "ContextJob")])["items"]
    shown = _job_names(item["values"].get("ContextJob") or {} for item in jobholders)
    # The marks sit on attributes named in the display language, so the same names on single attributes tell which is which.
    singles = bridge.get("/get", [*params, ("props", ",".join(f"{path}Attribute" for path in ATTRIBUTES.values()))])["items"]
    # The game leaves attributes without a value out of the marked groups, so it takes someone who has them all.
    index, raw = max(
        ((i, item["values"]) for i, item in enumerate(singles)), default=(0, {}),
        key=lambda one: sum(bool((one[1].get(f"{path}Attribute") or {}).get("PropertyValue")) for path in ATTRIBUTES.values()))
    someone = [*params, ("skip", index), ("take", 1)]
    keys = {(raw.get(f"{path}Attribute") or {}).get("Name"): field for field, path in ATTRIBUTES.items()}

    jobs = []
    for number, name in JOBS.items():
        items = bridge.get("/get", [*someone, ("ctx", f"JobType:{number}"), ("props", ",".join(_ATTRIBUTE_GROUPS))])["items"]
        marked = dict.fromkeys(
            keys.get(attribute.get("Name"))
            for item in items for group in _ATTRIBUTE_GROUPS for attribute in item["values"].get(group) or []
            if attribute.get("AttributeHighlightCategory") == _KEY)
        jobs.append({"job_type": number, "job": shown.get(number, name), "attributes": [key for key in marked if key]})
    return {"source": "game", "jobs": jobs}


def _job_names(jobs: Iterable[dict[str, Any]]) -> dict[int, str]:
    """The game's name for each job number. Youth team jobs share it under a longer name, so the shortest one counts."""
    names: dict[int, str] = {}
    for job in jobs:
        number, name = job.get("JobType"), job.get("JobString")
        if name and (number not in names or len(name) < len(names[number])):
            names[number] = name
    return names


def division_staff(bridge: Bridge) -> dict[str, Any]:
    """The staff of the other clubs in the user's division, as in club_staff, with the club each works for."""
    answers = [people(bridge, path) for path in _rivals(bridge)]
    result: dict[str, Any] = {"staff": [person for answer in answers for person in answer["staff"]]}
    unanswered = sum((Counter(answer.get("unanswered")) for answer in answers), Counter())
    return {"count": len(result["staff"])} | result | ({"unanswered": dict(unanswered)} if unanswered else {})


def search_staff(bridge: Bridge) -> dict[str, Any]:
    """Everyone the staff search in the game lists at the moment, clubless people included. Takes about 50 s.

    Always with type 2, the staff search: reading other types in turn seems to have changed the user's search."""
    first = _filled_search(bridge)
    staff = first["staff"]
    for skip in range(_PAGE, first["total"], _PAGE):
        page = _search_page(bridge, skip)
        if page["total"] != first["total"]:
            raise BridgeError("The staff search changed while it was read. Leave it alone in the game and try again.")
        staff += page["staff"]
    return {"count": len(staff), "staff": staff}


def _search_page(bridge: Bridge, skip: int) -> dict[str, Any]:
    return people(bridge, _SEARCH, [("ctx", "Type:2"), ("skip", skip), ("take", _PAGE)])


def _filled_search(bridge: Bridge) -> dict[str, Any]:
    """The first page, once the list has stopped growing. The first read after loading a save seems to start filling it."""
    total = None
    for _ in range(_TRIES):
        page = _search_page(bridge, 0)
        if page["total"] == total != _UNFILLED:
            return page
        total = page["total"]
        time.sleep(_WAIT)
    raise BridgeError(
        f"The staff search isn't complete yet, it lists {total} people. Open it in the game, wait a moment and try again.")


def person(bridge: Bridge, number: int) -> dict[str, Any]:
    """Someone of the user's club, another one in the division or the staff search, asked in this order."""
    for path in ("Team.StaffAllList", *_rivals(bridge)):
        for one in people(bridge, path)["staff"]:
            if one["id"] == number:
                return one
    for one in search_staff(bridge)["staff"]:
        if one["id"] == number:
            return one
    raise BridgeError(f"Nobody with the id {number} is in the staff search or works for a club of this division.")


def _rivals(bridge: Bridge) -> list[str]:
    own = bridge.get("/get", [("root", "Human"), ("props", "Team.UniqueId")])["values"].get("Team.UniqueId")
    teams = bridge.get("/get", [
        ("root", "Human"), ("list", "Team.Division.TeamList"), ("contexts", True), ("props", "UniqueId,Name,CanViewStaffList")])
    # Only what the game shows the manager on its own staff screens.
    return [
        f"Team.Division.TeamList[{index}].StaffAllList" for index, team in enumerate(teams["items"])
        if team["values"].get("UniqueId") != own and team["values"].get("CanViewStaffList")]


def people(
    bridge: Bridge, path: str = "Team.StaffAllList", extra: list[tuple[str, Any]] | None = None
) -> dict[str, Any]:
    wanted = [*_FIELDS.values(), "ContextJob", *([_CAN_SIGN] if path == _SEARCH else []), *(f"{name}Attribute" for name in ATTRIBUTES.values())]
    params = [("root", "Human"), ("list", path), ("contexts", True), ("props", ",".join(wanted))]
    answer = bridge.get("/get", params + (extra or []))
    items = answer["items"]
    result: dict[str, Any] = {"count": len(items), "staff": [_person(item["values"]) for item in items]}
    if "total" in answer:
        result["total"] = answer["total"]
    unanswered = Counter(name for item in items for name in open_properties(item))
    if unanswered:
        result["unanswered"] = dict(unanswered)
    return result


def _person(raw: dict[str, Any]) -> dict[str, Any]:
    person = {field: raw.get(path) for field, path in _FIELDS.items()}
    job = raw.get("ContextJob") or {}
    person["job_type"] = job.get("JobType")
    # The club's name alone doesn't tell: the game leaves it open for national teams' staff as well.
    person["free"] = str((job.get("Team") or {}).get("$type", "")).endswith("NullReference") if "Team" in job else None
    if str(person["contract_ends"]).startswith("1900"):  # the game's "no date"
        person["contract_ends"] = None
    if _CAN_SIGN in raw:
        person["can_be_offered_contract"] = raw[_CAN_SIGN]
    person["badges"] = _shown(person["badges"], "BadgeString")
    person["wage"] = _shown(person["wage"], "DisplayValue")
    person = {field: values.text(value) if isinstance(value, str) else value for field, value in person.items()}
    person["attributes"] = {
        # Attributes start at 1: 0 is the game's "no value", not a bad one.
        field: (raw.get(f"{path}Attribute") or {}).get("PropertyValue") or None for field, path in ATTRIBUTES.items()}
    person["levels"] = {field: level(value) for field, value in person["attributes"].items()}
    return person


def level(value: int | None) -> str | None:
    return next((name for highest, name in LEVELS.items() if value and value <= highest), None)


def _shown(value: Any, ending: str) -> str | None:
    """The text in one of the game's records, whose key ends the same way everywhere."""
    if not isinstance(value, dict):
        return value
    return next((text for key, text in value.items() if key.endswith(ending) and isinstance(text, str)), None)
