"""What the user's assistant in the game advises for the next match: team instructions, opposition instructions, and what is set.

The message "Ratschläge zur Taktik" has only an opening sentence in its text. The advice itself stands in the staff meeting."""

import re
from collections.abc import Callable
from typing import Any

from . import values
from .bridge import Bridge, BridgeError

_ROOT = [("root", "Human"), ("contexts", True)]
# The same meeting in two places: what is open now, and what was put together for the day.
_MEETINGS = [
    ("Club.StaffMeetingAllCategories", "StaffMeetingAllCategoriesSplitTopicList.TacticsAdviceData", []),
    ("Club.TacticalAdviceMeeting", "StaffMeetingSplitTopicsList", [("ref", "Date:game/CurrentGameDate")]),
]
_TACTIC = [*_ROOT, ("ctx", "Boolean:true")]
_ORDERS = {"marking": "OppositionPlayerMarkingString", "pressing": "OppositionPlayerPressingTriggerString",
           "tackling": "OppositionPlayerTacklingString", "show_onto_foot": "OppositionPlayerShowOnToFootString"}


def advice(bridge: Bridge) -> dict[str, Any]:
    left: dict[str, str] = {}

    def part(name: str, read: Callable[[], Any]) -> Any:
        try:
            return read()
        except BridgeError as error:
            left[name] = str(error)
            return None

    meeting = part("staff_meeting", lambda: _meeting(bridge))
    suggested = part("opposition_instructions_advised", lambda: _suggested(bridge))
    given = part("opposition_instructions_set", lambda: _given(bridge))
    if len(left) == 3:  # no game, or a plugin that doesn't know these reads
        raise BridgeError(left["staff_meeting"])
    return {**(meeting or {}), "opposition_instructions_advised": suggested, "opposition_instructions_set": given} | (
        {"unanswered": left} if left else {})


def _meeting(bridge: Bridge) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for place, category, more in _MEETINGS:
        query = [*_ROOT, *more]
        head = bridge.get("/get", [*query, ("base", place), ("props", "TacticalMeetingOppositionString,TacticalMeetingCompetitionString")])["values"]
        by = bridge.get("/get", [*query, ("base", f"{place}.{category}"), ("props", "SuggestionProvider.Name")])["values"]
        topics = f"{place}.{category}.StaffMeetingSplitTopicsList"
        found = {
            "against": _filled(head.get("TacticalMeetingOppositionString")),
            "competition": _filled(head.get("TacticalMeetingCompetitionString")),
            "by": by.get("SuggestionProvider.Name"),
            "advice": _topics(bridge, query, f"{topics}.StaffMeetingActionableSuggestions"),
            "observations": _topics(bridge, query, f"{topics}.StaffMeetingObservations"),
        }
        if found["advice"] or found["observations"]:
            break
    return found


def _filled(text: str | None) -> str | None:
    """While there is no meeting, the game leaves its gaps open: "gegen team#1"."""
    return None if re.search(r"\w#\d", text or "") else values.text(text)


def _topics(bridge: Bridge, query: list[tuple[str, Any]], place: str) -> list[dict[str, Any]]:
    rows = bridge.get("/get", [*query, ("list", place), ("props", "TopicName,IntroString,SuggestionList")])["items"]
    return [{"topic": values.text(raw.get("TopicName")), "items": [{
        "text": values.text(one.get("SuggestionExplanationString")), "applied": one.get("IsSuggestionActioned"),
    } for one in raw.get("SuggestionList") or []]} for raw in (row["values"] for row in rows)]


def _suggested(bridge: Bridge) -> list[dict[str, Any]]:
    rows = bridge.get("/get", [*_TACTIC, ("list", "Team.Tactic.AllOppositionInstructionSuggestions"), (
        "props", "Player.UniqueId,Player.Name,FeedbackString")])["items"]
    return [{"id": raw.get("Player.UniqueId"), "name": raw.get("Player.Name"), "text": values.text(raw.get("FeedbackString"))}
            for raw in (row["values"] for row in rows)]


def _given(bridge: Bridge) -> list[dict[str, Any]]:
    """Of the players the game expects to start, those who have an instruction against them."""
    rows = bridge.get("/get", [*_TACTIC, ("list", "Team.Tactic.NextOppositionInstructions.OppositionPredictedLineupInstructions"), (
        "props", ",".join(["Player.UniqueId", "Player.Name", *_ORDERS.values()]))])["items"]
    result = []
    for raw in (row["values"] for row in rows):
        if orders := {name: order for name, path in _ORDERS.items() if (order := values.text(raw.get(path)))}:
            result.append({"id": raw.get("Player.UniqueId"), "name": raw.get("Player.Name")} | orders)
    return result
