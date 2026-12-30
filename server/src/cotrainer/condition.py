"""How the players are: fitness, injuries, bans, morale, happiness and development."""

from typing import Any

from . import training, values
from .bridge import Bridge
from .game import eligibility, open_properties, squad_player, squad_rows
from .lineup import stars_of, with_stars

_CONDITION = {
    "id": "UniqueId",
    "name": "Name",
    "condition": "Condition",
    "condition_text": "ConditionString",
    "sharpness": "Sharpness",
    "sharpness_text": "SharpnessStatusDescription",
    "match_load": "MatchLoadDescription",
    "injury_risk_reason": "InjuryRiskFactorReason",
    "morale": "MoraleString",
}
_INJURY = {
    "description": "InjuryDescription", "since": "InjuryDate", "expected_absence": "InjuryDurationShort",
    "shortest_absence_days": "InjuryReturnDays", "cause": "InjuryCauseString",
}
_HAPPINESS = {
    "club": "HappinessClub", "management": "HappinessManagement", "playing_time": "HappinessPlayingTime",
    "training": "HappinessTraining", "treatment": "HappinessTreatment",
}
ATTRIBUTES = {
    "technical": "AttributesTechnical", "set_pieces": "AttributesSetPieces", "mental": "AttributesMental",
    "physical": "AttributesPhysical",
}
KEEPER_ATTRIBUTES = {
    "goalkeeping": "AttributesGoalkeeping", "technical": "AttributesTechnicalGoalkeeping", "mental": "AttributesMental",
    "physical": "AttributesPhysical",
}
# Without a role the game leaves attributes and progress open; 0 stands for none in particular.
ATTRIBUTE_CONTEXTS = [("ctx", "RoleMask:u:0"), ("ref", "Judge:Team.Manager"), ("ref", "team:Team")]
_REPORT = "PlayerTraining.ProgressReport"
IS_KEEPER = f"{_REPORT}.IsGoalkeeper"
ATTRIBUTE_PATHS = list(dict.fromkeys([*ATTRIBUTES.values(), *KEEPER_ATTRIBUTES.values()]))


_FOCUS = {
    "chosen": "PlayerTraining.AdditionalFocus.IndividualTrainingType",
    "options": "PlayerTraining.AdditionalFocus.PossibleIndividualTrainingTypes",
    "role": "PlayerTraining.TrainingPosition.TargetRole.TacticsRoleID",
}


def attribute_groups(raw: dict[str, Any]) -> dict[str, str]:
    """Which groups a player's profile shows. The game answers all of them for everyone."""
    return KEEPER_ATTRIBUTES if raw.get(IS_KEEPER) else ATTRIBUTES


def squad_condition(bridge: Bridge) -> dict[str, Any]:
    extra = ["IsInjured", "CurrentInjury", "CurrentInjuryIsRecurring", "BansOverview", "PlayerStatusFlagsForTeam"]
    rows, unanswered = squad_rows(bridge, [*_CONDITION.values(), *extra])
    result: dict[str, Any] = {"players": [fitness(raw) for _, raw in rows]}
    if unanswered:
        result["unanswered"] = unanswered
    return result


def fitness(raw: dict[str, Any]) -> dict[str, Any]:
    player = {field: _clean(raw.get(path)) for field, path in _CONDITION.items()}
    if player["condition"] == -1:
        player["condition"] = None
    # The game fills CurrentInjury with placeholders for healthy players, and BansOverview with mere card counts.
    injury = raw.get("CurrentInjury") or {}
    player["injury"] = None
    if raw.get("IsInjured"):
        player["injury"] = {field: _clean(injury.get(name)) for field, name in _INJURY.items()}
        player["injury"]["recurring"] = raw.get("CurrentInjuryIsRecurring")
    player["bans"] = [
        {"scope": ban.get("BanScopeString"), "reason": _clean(ban.get("Name")), "matches_remaining": ban.get("BanCountRemaining")}
        for ban in raw.get("BansOverview") or [] if ban.get("BanIsActive")]
    player["status"] = [
        {"title": flag.get("StatusTitleFull"), "reason": _clean(flag.get("StatusReason"))}
        for flag in raw.get("PlayerStatusFlagsForTeam") or []]
    return player | eligibility(raw.get("PlayerStatusFlagsForTeam"))


def player_happiness(bridge: Bridge, player_id: int) -> dict[str, Any]:
    paths = [
        "UniqueId", "Name", "MoraleString", *_HAPPINESS.values(), "HappinessPositives", "HappinessNegatives",
        "PlayingTimeHappinessLongText", "ExpectedPlayingTimeDescriptionText", "ExpectedVsPromisedPlayingTimeText",
        "ActivePromisesCount", "CanViewPlayingTimeInfo"]
    answer = squad_player(bridge, player_id, paths)
    raw = answer["values"]
    areas = {}
    for field, path in _HAPPINESS.items():
        area = raw.get(path) or {}
        # The game's stand-in for a player who is away, such as on loan.
        if area.get("Severity") == -111 or (field == "playing_time" and raw.get("CanViewPlayingTimeInfo") is False):
            continue
        areas[field] = {
            "summary": _clean(area.get("Description")),
            "pros": _texts(area.get("ProsList")),
            "cons": _texts(area.get("ConsList")),
        }
    return _with_open(answer, {
        "id": raw.get("UniqueId"),
        "name": raw.get("Name"),
        "morale": raw.get("MoraleString"),
        "positives": _texts(item.get("Name") for item in raw.get("HappinessPositives") or []),
        "negatives": _texts(item.get("Name") for item in raw.get("HappinessNegatives") or []),
        "areas": areas,
        "playing_time": None if raw.get("CanViewPlayingTimeInfo") is False else {
            "feeling": _clean(raw.get("PlayingTimeHappinessLongText")),
            "expects": _clean(raw.get("ExpectedPlayingTimeDescriptionText")),
            "against_promise": _clean(raw.get("ExpectedVsPromisedPlayingTimeText")),
        },
        "active_promises": raw.get("ActivePromisesCount"),
    })


def player_development(bridge: Bridge, player_id: int) -> dict[str, Any]:
    report = {"summary": f"{_REPORT}.ProgressionSummary", "observation": f"{_REPORT}.ProgressionObservation"}
    trained = "PlayerTraining.TrainingPosition"
    paths = ["UniqueId", "Name", "Age", IS_KEEPER, trained, *ATTRIBUTE_PATHS, *report.values(), *training.PLAYER_PATHS]
    answer = squad_player(bridge, player_id, paths, ATTRIBUTE_CONTEXTS)
    raw = answer["values"]
    own_training = training.individual(raw)
    identity = {"id": own_training.pop("id"), "name": own_training.pop("name")}
    # Players out on loan train elsewhere: the game answers with stand-ins that look real.
    if trained in raw and raw[trained] is None:
        own_training = None
        answer = answer | {"pending": [path for path in answer.get("pending", []) if not path.startswith(f"{trained}.")]}
    attributes = {group: [attribute(item) for item in raw.get(path) or []] for group, path in attribute_groups(raw).items()}
    ids = {item["name"]: item["attribute_id"] for group in attributes.values() for item in group}
    overview = _overview(bridge, player_id, ids)
    if own_training is None:
        overview |= {"focus": [], "focus_options": [], "trained_role_id": None}
    return _with_open(answer, {
        **identity,
        "age": raw.get("Age"),
        **{field: _clean(raw.get(path)) for field, path in report.items()},
        "attributes": attributes,
        "training": own_training,
        **overview,
    })


def _overview(bridge: Bridge, player_id: int, ids: dict[str | None, int | None]) -> dict[str, Any]:
    """What else the profile shows at a glance. Only for the first team: the game was checked with that list."""
    first = [("root", "Human"), ("list", "Team.Players"), ("contexts", True)]
    rows = bridge.get("/get", [*first, *ATTRIBUTE_CONTEXTS, ("props", ",".join([
        "UniqueId", *(f"Footedness.{side}Footedness{suffix}" for side in ("Left", "Right") for suffix in ("", "String")),
        "CanViewPlayerTraits", "PlayerTraits", "CoachCurrentAbilityStarRange", "CoachPotentialAbilityStarRange", "GoalkeepingRating",
        "CanViewPositionalAbilities", "PositionalAbilities", *_FOCUS.values()]))])["items"]
    raw = next(iter(with_stars(bridge, [*first, *ATTRIBUTE_CONTEXTS], [row["values"] for row in rows if row["values"].get("UniqueId") == player_id])), {})

    def trained(focus: dict[str, Any]) -> list[int]:
        # The game names the attributes and gives their values, but not their numbers.
        return [number for item in focus.get("ImportantAttributes") or [] if (number := ids.get(item.get("Name"))) is not None]

    focus = raw.get(_FOCUS["chosen"]) or {}
    return {
        "feet": {side.lower(): {
            "level": _level(raw.get(f"Footedness.{side}Footedness")), "text": _clean(raw.get(f"Footedness.{side}FootednessString")),
        } for side in ("Left", "Right")} if raw else None,
        "traits": [name for item in raw.get("PlayerTraits") or [] if (name := _trait(item))] if raw.get("CanViewPlayerTraits") else None,
        "ability_stars": stars_of(raw.get("CoachCurrentAbilityStarRange")),
        "potential_stars": stars_of(raw.get("CoachPotentialAbilityStarRange")),
        "keeper_rating": raw.get("GoalkeepingRating"),
        "positions": [
            {"name": item.get("DisplayValue"), "level": _level(item.get("PropertyValue"))} for item in raw.get("PositionalAbilities") or []
            # The sweeper comes without a name, the game doesn't use that position any more.
            if item.get("DisplayValue")
        ] if raw.get("CanViewPositionalAbilities") else None,
        "trained_role_id": raw.get(_FOCUS["role"]),
        "focus": trained(focus) if focus.get("IsActive") else [],
        "focus_options": [
            {"name": _clean(option.get("Name")), "recommended": option.get("Recommended"), "attributes": trained(option)}
            for option in raw.get(_FOCUS["options"]) or [] if _clean(option.get("Name"))],
    }


def _level(value: int | None) -> int | None:
    """The step of six behind the word the game shows, from 1 (not at all) to 6 (as good as it gets). The game's own number
    from 1 to 20 isn't shown to the manager."""
    return None if not value else sum(value >= bound for bound in (1, 5, 9, 12, 15, 18))


def _trait(item: Any) -> str | None:
    """No trait was on the player this was first read from, so take the name from wherever the game puts texts."""
    if isinstance(item, dict):
        item = next((item[key] for key in ("DisplayValue", "Name", "Text", "PropertyValue") if isinstance(item.get(key), str)), None)
    return values.text(item) if isinstance(item, str) else None


def attribute(item: dict[str, Any]) -> dict[str, Any]:
    shown = item.get("AttributeValues") or {}
    low, high = shown.get("AttributeMinValue"), shown.get("AttributeMaxValue")
    return {
        # The number stays while the name follows the game's language.
        "attribute_id": (item.get("AttributeTypeInfo") or {}).get("ID"),
        "name": (item.get("AttributeTypeInfo") or {}).get("Name"),
        # A range where the scouts aren't sure.
        "value": low if low == high else f"{low}-{high}",
        "improvement_level": shown.get("AttributeImprovementLevel"),
    }


def _with_open(answer: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    left = open_properties(answer)
    return result | {"unanswered": left} if left else result


def _clean(value: Any) -> Any:
    return values.text(value) if isinstance(value, str) else value


def _texts(items: Any) -> list[str]:
    return [text for item in items or [] if (text := values.text(item))]
