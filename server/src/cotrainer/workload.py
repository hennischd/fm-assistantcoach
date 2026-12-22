"""Who needs a rest, who needs match practice, and where the next matches come close together.

The game gives condition, sharpness, minutes and its injury risk factor. The limits below are the
co-trainer's own guide values, not the game's. The texts are shown to the user, hence German."""

import re
from datetime import date
from typing import Any

from . import condition, game, matches, training
from .bridge import Bridge

# One full match a week makes 180 minutes in the game's 14 days. Studies of real teams found more injuries with two
# matches a week than with one (Dupont et al. 2010, pubmed.ncbi.nlm.nih.gov/20400751), so the limits lie in between.
MANY_MINUTES, VERY_MANY_MINUTES = 240, 330
# Percent, as the game shows them.
TIRED, VERY_TIRED = 85, 70
RUSTY = 70
# Fewer days than this between two matches leave little time to recover.
SHORT_BREAK = 4

# The plan names its sessions only in the display language, so just these two are understood.
_RECOVERY = {"Erholung", "Pause", "Recovery", "Rest"}
_FITNESS = ("konditionstraining", "conditioning")
_LIGHT = ("leicht", "light")
_HALF = ("halb", "half")

_ADVICE = {
    "rest": "Ein bis zwei Tage Pause geben.",
    "ease": "Intensität halbieren oder im nächsten Spiel schonen.",
    "watch": "Im Auge behalten und nicht zusätzlich belasten.",
    "match_practice": "Braucht Spielpraxis, am besten erst mit Kurzeinsätzen.",
}


def workload_check(bridge: Bridge) -> dict[str, Any]:
    """Every player who stands out, the most urgent first, and the breaks between the next matches."""
    squad = game.squad(bridge)
    # Players out on loan train and play elsewhere.
    away = {player["id"] for player in squad["players"] if player["on_loan"] and player["club"] != player["contract_club"]}
    states = condition.squad_condition(bridge)
    trained = training.managed_training(bridge)
    individual = {player["id"]: player for player in trained["players"]}
    here = [player for player in states["players"] if player["id"] not in away]
    found = [result for player in here if (result := _judge(player, individual.get(player["id"], {})))]
    order = list(_ADVICE)
    result = {
        "players": sorted(found, key=lambda player: order.index(player["level"])),
        "injured": [{"id": player["id"], "name": player["name"], **player["injury"]} for player in here if player["injury"]],
        "breaks": _breaks(matches.matches(bridge)),
        "plan": _plan(trained["weeks"]),
        "limits": {
            "many_minutes": MANY_MINUTES, "very_many_minutes": VERY_MANY_MINUTES, "tired": TIRED, "very_tired": VERY_TIRED,
            "rusty": RUSTY, "short_break_days": SHORT_BREAK},
    }
    return result | ({"unanswered": states["unanswered"]} if "unanswered" in states else {})


def _judge(player: dict[str, Any], own_training: dict[str, Any]) -> dict[str, Any] | None:
    # The medical team looks after the injured.
    if player["injury"]:
        return None
    fitness, sharpness, risk = player["condition"], player["sharpness"], player["injury_risk_reason"]
    minutes = minutes_played(player["match_load"])
    played, tired = minutes or 0, fitness is not None and fitness < TIRED
    # Without minutes known, low sharpness alone doesn't show that someone hasn't played.
    rusty = minutes == 0 and sharpness is not None and sharpness < RUSTY

    if fitness is not None and fitness < VERY_TIRED:
        level = "rest"
    elif tired or played >= VERY_MANY_MINUTES or (played >= MANY_MINUTES and risk):
        level = "ease"
    elif rusty:
        level = "match_practice"
    elif played >= MANY_MINUTES or risk:
        level = "watch"
    else:
        return None

    reasons = []
    if tired:
        reasons.append(f"Kondition nur {fitness} %")
    if played >= MANY_MINUTES:
        reasons.append(f"{played} Minuten in 14 Tagen")
    if rusty:
        reasons.append(f"Spielfitness {sharpness} %, kein Einsatz in 14 Tagen")
    if risk:
        reasons.append(f"Risikofaktor laut Spiel: {risk}")
    advice = _ADVICE[level]
    if level == "ease" and _says(own_training.get("intensity"), _HALF):
        advice = "Trainiert schon mit halber Intensität. So lassen und im nächsten Spiel schonen."
    return {"id": player["id"], "name": player["name"], "level": level, "reasons": reasons, "advice": advice,
            "condition": fitness, "sharpness": sharpness, "minutes_14_days": minutes}


def _says(text: str | None, words: tuple[str, ...]) -> bool:
    return any(word in (text or "").lower() for word in words)


def _plan(weeks: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    """What stands in the way of recovery around the matches from today on. None if the session names aren't understood."""
    days = [day for week in weeks for day in week["days"]]
    if not any(session in _RECOVERY for day in days for session in day["sessions"]):
        return None
    found = []
    for before, after in zip(days, days[1:]):
        if before.get("match") and not after["passed"] and not after.get("match"):
            hard = [session for session in after["sessions"] if session not in _RECOVERY]
            if hard:
                found.append({"date": after["date"], "problem": "Am Tag nach dem Spiel steht Training an.", "sessions": hard,
                              "advice": "Durch Erholung oder Pause ersetzen."})
        if after.get("match") and not before["passed"] and not before.get("match"):
            hard = [session for session in before["sessions"] if _says(session, _FITNESS) and not _says(session, _LIGHT)]
            if hard:
                found.append({"date": before["date"], "problem": "Am Tag vor dem Spiel steht Konditionstraining an.",
                              "sessions": hard, "advice": "In die Wochenmitte legen."})
    return found


def minutes_played(text: str | None) -> int | None:
    """267 from "3 Spiele (267/270 Minuten) in letzten 14 Tagen": the number before the slash, in any language."""
    found = re.search(r"(\d+)\s*/\s*\d+", text or "")
    return int(found[1]) if found else None


def _breaks(season: dict[str, Any]) -> list[dict[str, Any]]:
    """The days from each match to the next, from the last one played on."""
    row = [match for match in [*season["played"][-1:], *season["upcoming"]] if match["date"]]
    result = []
    for before, after in zip(row, row[1:]):
        days = (date.fromisoformat(after["date"][:10]) - date.fromisoformat(before["date"][:10])).days
        result.append({
            "from": before["date"][:10], "to": after["date"][:10], "opponent": after["opponent"], "days": days,
            "short": days < SHORT_BREAK})
    return result
