"""The in-game assistant's advice. Its texts are from screenshots of 2026-12-25; the shape around them follows the game's schema."""

import pytest
from conftest import row

from cotrainer import staff_advice
from cotrainer.bridge import BridgeError

CROSSES = "Es könnte von Vorteil sein, wenn wir die TSG Hoffenheim zu Flanken einladen würden."
TACKLE = "Wir sollten unsere Spieler anweisen, Leon Avdullahu hart zu tackeln."
MEETING = "Club.StaffMeetingAllCategories"
TODAY = "Club.TacticalAdviceMeeting"


def game(fake, meeting):
    """The advice stands in one of the two meetings, the other is empty."""
    bridge, answers, requests = fake

    def get(query):
        place = (query.get("base") or query.get("list"))[0]
        if place.endswith("StaffMeetingActionableSuggestions"):
            rows = [{"TopicName": "Mannschaftsanweisungen hinzufügen (5)", "SuggestionList": [
                {"SuggestionExplanationString": CROSSES, "IsSuggestionActioned": False}]}] if place.startswith(meeting) else []
        elif place.endswith("StaffMeetingObservations"):
            rows = []
        elif place.endswith("AllOppositionInstructionSuggestions"):
            rows = [{"Player.UniqueId": 7, "Player.Name": "Leon Avdullahu", "FeedbackString": TACKLE}]
        elif place.endswith("OppositionPredictedLineupInstructions"):
            rows = [{"Player.UniqueId": 7, "Player.Name": "Leon Avdullahu", "OppositionPlayerTacklingString": "Hart", "OppositionPlayerMarkingString": "-"},
                    {"Player.UniqueId": 8, "Player.Name": "Oliver Baumann"}]
        else:
            return 200, row({"TacticalMeetingOppositionString": "TSG Hoffenheim", "SuggestionProvider.Name": "Armin Reutershahn"})
        return 200, {"count": len(rows), "items": [row(values) for values in rows]}

    answers["/get"] = get
    return bridge, answers, requests


@pytest.mark.parametrize("meeting", [MEETING, TODAY])
def test_advice_and_what_is_set(fake, meeting):
    found = staff_advice.advice(game(fake, meeting)[0])
    assert (found["against"], found["by"]) == ("TSG Hoffenheim", "Armin Reutershahn")
    assert found["advice"] == [{"topic": "Mannschaftsanweisungen hinzufügen (5)", "items": [{"text": CROSSES, "applied": False}]}]
    assert found["opposition_instructions_advised"] == [{"id": 7, "name": "Leon Avdullahu", "text": TACKLE}]
    assert found["opposition_instructions_set"] == [{"id": 7, "name": "Leon Avdullahu", "tackling": "Hart"}]
    assert "unanswered" not in found


@pytest.mark.parametrize("meeting, topics", [("neither", 0), (MEETING, 1)])
def test_match_without_a_name(fake, meeting, topics):
    """As read on 2026-12-25: a week before the match without advice, on its day with what the user hadn't taken."""
    bridge, answers, _ = game(fake, meeting)
    get = answers["/get"]
    answers["/get"] = lambda query: (200, row({"TacticalMeetingOppositionString": "gegen team#1", "TacticalMeetingCompetitionString": "comp#1"})) if (
        "TacticalMeeting" in query["props"][0]) else get(query)
    found = staff_advice.advice(bridge)
    assert (found["against"], found["competition"], len(found["advice"])) == (None, None, topics)
    assert found["opposition_instructions_advised"]


def test_keeps_the_rest_if_a_part_is_refused(fake):
    bridge, answers, _ = game(fake, MEETING)
    get = answers["/get"]
    answers["/get"] = lambda query: (400, "no such list") if "NextOpposition" in query.get("list", [""])[0] else get(query)
    found = staff_advice.advice(bridge)
    assert found["advice"] and found["opposition_instructions_set"] is None
    assert list(found["unanswered"]) == ["opposition_instructions_set"]


def test_says_why_if_nothing_can_be_read(fake):
    bridge, answers, _ = fake
    answers["/get"] = lambda query: (400, "Not on the list of checked reads")
    with pytest.raises(BridgeError, match="checked reads"):
        staff_advice.advice(bridge)


def test_never_reads_with_another_team(fake):
    bridge, _, requests = game(fake, TODAY)
    staff_advice.advice(bridge)
    assert {ref for _, query in requests for ref in query.get("ref", [])} == {"Date:game/CurrentGameDate"}
