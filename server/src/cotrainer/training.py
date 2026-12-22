"""The training plan and what each player trains."""

from collections import Counter
from typing import Any

from . import matches, values
from .bridge import Bridge
from .game import open_properties

_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# The game's numbers for a calendar entry.
_SESSION, _MATCH = 1000, 1001

_PLAYER = {
    "position": "PlayerTraining.TrainingPosition.Position",
    "role_in_possession": "PlayerTraining.TrainingPosition.TargetRole.TacticsRoleName",
    "role_out_of_possession": "PlayerTraining.OOPTraining.IndividualOOPTrainingRoleRow",
    "additional_focus": "PlayerTraining.AdditionalFocus.IndividualTrainingTypeRow",
    "intensity": "PlayerTraining.TrainingIntensityOrRest.IndividualTrainingIntensityRow",
    "intensity_set_automatically": "PlayerTraining.TrainingIntensityOrRest.IndividualTrainingIntensityAutoSelected",
    "rest_days_remaining": "PlayerTraining.TrainingIntensityOrRest.RestDaysRemaining",
    "training_rating": "PlayerTraining.TrainingRating",
    "workload": "PlayerTraining.Workload",
}
PLAYER_PATHS = list(_PLAYER.values())


def managed_training(bridge: Bridge) -> dict[str, Any]:
    plan = bridge.get("/get", [
        ("root", "Human"), ("base", "TrainingCalendar"), ("ref", "Date:game/CurrentGameDate"), ("contexts", True),
        ("props", "WeeksOverview,TrainingScheduleName")])
    opponents = {match["date"][:10]: match for match in matches.matches(bridge)["upcoming"] if match["date"]}
    weeks = [_week(week, opponents) for week in plan["values"].get("WeeksOverview") or []]

    squad = bridge.get("/get", [
        ("root", "Human"), ("list", "Team.TeamTraining.TrainingSquad"), ("ref", "Judge:Team.Manager"), ("contexts", True),
        ("props", ",".join(["UniqueId", "Name", *PLAYER_PATHS]))])
    result: dict[str, Any] = {
        "schedule": plan["values"].get("TrainingScheduleName"),
        "weeks": weeks,
        "players": [individual(item["values"]) for item in squad["items"]],
    }
    unanswered = Counter(name for answer in [plan, *squad["items"]] for name in open_properties(answer))
    if unanswered:
        result["unanswered"] = dict(unanswered)
    return result


def individual(raw: dict[str, Any]) -> dict[str, Any]:
    player = {"id": raw.get("UniqueId"), "name": raw.get("Name")}
    for field, path in _PLAYER.items():
        value = raw.get(path)
        if isinstance(value, dict):
            value = value.get("DisplayValue")
        player[field] = values.text(value) if isinstance(value, str) else value
    player["position"] = values.position(player["position"])
    # One decimal in the game, stored as 7.0999999; 0 means no rating.
    player["training_rating"] = round(player["training_rating"], 1) if player["training_rating"] else None
    return player


def _week(raw: dict[str, Any], opponents: dict[str, dict[str, Any]]) -> dict[str, Any]:
    days = [_day(raw[name], opponents) for name in _DAYS if raw.get(name)]
    sessions = Counter(session for day in days for session in day["sessions"])
    return {"starts": raw.get("WeekStartDate"), "days": days, "session_counts": dict(sessions.most_common())}


def _day(raw: dict[str, Any], opponents: dict[str, dict[str, Any]]) -> dict[str, Any]:
    events = raw.get("Events") or []
    day = {
        "date": raw.get("Date"),
        "passed": raw.get("HasDayPassed"),
        "today": raw.get("IsCurrentDay"),
        "sessions": [event.get("SessionName") for event in events if event.get("calendarevent") == _SESSION],
    }
    if any(event.get("calendarevent") == _MATCH for event in events):
        match = opponents.get(str(raw.get("Date"))[:10], {})
        day["match"] = {key: match.get(key) for key in ("opponent", "venue", "competition")} if match else True
    return day
