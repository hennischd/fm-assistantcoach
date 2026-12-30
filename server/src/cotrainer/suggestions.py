"""What could help in the match being played: changes of players and of team instructions, each with its reason.

These are rules of thumb of our own, not the game's. They only use numbers the game shows its manager, and nothing is changed
in the game. The page words them; here they are keys and numbers."""

import re
from typing import Any

from . import lineup, substitutes, tactics, values
from .bridge import Bridge, BridgeError
from .game import squad_rows

# Each menu's options from one end to the other. None stands for the middle one, whose key differs from menu to menu.
MENUS: dict[str, list[tuple[str, tuple[str, ...] | None]]] = {
    "passing": [("much_shorter", ("PassingStyleMuchShorter",)), ("shorter", ("PassingStyleShorter",)), ("balanced", None),
                ("more_direct", ("PassingStyleMoreDirect",)), ("much_more_direct", ("PassingStyleMuchMoreDirect",))],
    "tempo": [("much_lower", ("MuchLowerTempo",)), ("lower", ("LowerTempo",)), ("standard", None), ("higher", ("HigherTempo",)),
              ("much_higher", ("MuchHigherTempo",))],
    "width": [("much_narrower", ("SetupMuchNarrowerInPossession",)), ("narrower", ("SetupNarrowerInPossession",)), ("standard", None),
              ("wider", ("SetupWiderInPossession",)), ("much_wider", ("SetupMuchWiderInPossession",))],
    "line_of_engagement": [("low", ("LineOfEngagementLow", "LineOfEngagementLower")), ("mid", None),
                           ("high", ("LineOfEngagementHigh", "LineOfEngagementHigher"))],
    "defensive_line": [("much_deeper", ("MuchDeeperDefensiveLine",)), ("deeper", ("DeeperDefensiveLine",)),
                       ("standard", None), ("higher", ("DefensiveLineHigherDefensiveLine", "HigherDefensiveLine")),
                       ("much_higher", ("DefensiveLineMuchHigher", "MuchHigherDefensiveLine"))],
    "pressing": [("much_less", ("PressingIntensityMuchLower",)), ("less", ("PressingIntensityLower",)), ("balanced", None),
                 ("more", ("PressingIntensityHigher",)), ("much_more", ("PressingIntensityMuchHigher",))],
    "defensive_transition": [("regroup", ("DefenceTransitionRegroup",)), ("standard", None), ("counterpress", ("DefenceTransitionCounterpress",))],
    "opposing_crosses": [("stop", ("CrossStop",)), ("balanced", None), ("invite", ("CrossInvite",))],
    "long_shots": [("less", ("ShotsFromDistanceStayPatient",)), ("balanced", None), ("more", ("ShotsFromDistanceShootOnSight",))],
}
_READABLE = [menu for menu in MENUS if menu in tactics.INSTRUCTIONS]
_WITHOUT_BALL = {"line_of_engagement", "defensive_line", "pressing", "defensive_transition", "opposing_crosses"}

# Before this minute the numbers say nothing yet.
_EARLY = 15
# Under 70 the legs get heavy, as the page marks it. Before half-time only somebody much more tired should come off.
_TIRED, _EXHAUSTED = 70, 60
_WEAK, _STRONG = 6.4, 7.5
# Who comes on has to be clearly fresher.
_FRESHER = 10
# From here on somebody new hardly gets to help, and a changed instruction hardly shows.
_LATE_CHANGE, _LATE_INSTRUCTION = 85, 90
# Most competitions allow five changes, at three times during play. Holds where the match's own rule can't be read.
_CHANGES, _WINDOWS = 5, 3
# Changes made in a break don't count as one of these times. The game gives them the minute the break began.
_BREAKS = {45, 90, 105}
_SHOWN = 3
_BOOKED_RISK = {"DR", "DL", "DC", "WBR", "WBL", "DM"}
# The staff's advice is prose in the game's language. These words tell what it is about, and which way it goes.
_ABOUT = {
    "tempo": r"\btempo", "width": r"\b(breite|breiter|enger|width|wider|narrower)", "pressing": r"\bpress(?!ing-?lini)", "passing": r"\b(pass|päss)",
    "line_of_engagement": r"\b(pressing-?linie|line of engagement)", "defensive_line": r"\b(defensivlinie|abwehrlinie|abwehrkette|defensive line)",
    "mentality": r"\b(mentalität|mentality)",
    "opposing_crosses": r"\b(gegnerische\w* flanken|flanken\w* (des gegners|zu\w*lassen|verhindern|unterbinden)|(stop|invite) crosses)",
    "long_shots": r"\b(schießen bei freier bahn|fernschüsse|shoot on sight|shots from distance|long shots)",
}
_MORE = r"\b(höher|erhöh|schneller|mehr\b|häufiger|stärker|intensiver|offensiver|breiter|direkter|zu\w*lassen|bei freier bahn|on sight|higher|increas|rais|faster|quicker|more\b|wider|push|invite)"
_LESS = r"\b(niedriger|tiefer|verringer|reduzier|senk|langsamer|weniger|seltener|defensiver|vorsichtiger|enger|kürzer|verhinder|unterbind|lower|reduc|decreas|slower|less\b|deeper|narrower|shorter|drop|stop)"
# "Entferne Teamanweisung: …" names what is set now, so the advice goes the other way.
_REMOVE = r"\b(entfern|remove)"
_OPPOSITION = r"gegneranweisung|opposition instruction"
_CHANGE = r"wechsel|\b(bring|ersetz|substitut|replac|take off|swap)"
# Advice from long ago was given for another state of the match.
_RECENT = 20

_squad: dict[str, Any] = {}


def read(bridge: Bridge, now: dict[str, Any]) -> dict[str, Any]:
    """The suggestions for live.current()'s answer. What can't be read costs only what depends on it."""
    unread = []
    try:
        options, mentality = _instructions(bridge)
    except BridgeError:
        options, mentality = {}, None
        unread.append("tactic")
    try:
        people = _people(bridge, now)
    except BridgeError:
        people = {}
        unread.append("squad")
    # What is set is None for a menu the game didn't answer.
    chosen = {menu: MENUS[menu][place][0] if (place := _place(menu, options)) is not None else None for menu in _READABLE} | {"mentality": mentality}
    planned = substitutes.planned(now["date"], now["opponent"])
    return suggest(now, options, mentality, people, planned, _rule(bridge, now)) | {"unread": unread, "set": chosen}


def _rule(bridge: Bridge, now: dict[str, Any]) -> tuple[int, int | None]:
    """How many changes the match allows, and at how many times. While it is played the game still names it as the next one."""
    try:
        raw = bridge.get("/get", [("root", "Human"), ("base", "Team.NextFixture"), ("contexts", True), (
            "props", "FixtureDate,HomeTeam.Name,AwayTeam.Name,MatchRules.SubstituteString")])["values"]
    except BridgeError:
        return limits(None)
    same = raw.get("FixtureDate") == now["date"] and {raw.get("HomeTeam.Name"), raw.get("AwayTeam.Name")} == {now["team"], now["opponent"]}
    given = raw.get("MatchRules.SubstituteString") if same else None
    return limits(" ".join(map(str, given)) if isinstance(given, list) else given)


def limits(rule: str | None) -> tuple[int, int | None]:
    """The changes and the times for them in the game's sentence, e.g. "Von bis zu 12 Spielern auf der Bank können in 3
    Wechselzeitpunkten maximal 5 eingesetzt werden". Only its German wording is known; None if it names no times."""
    changes = re.search(r"\bmaximal (\d+)", rule or "", re.IGNORECASE)
    if not changes:
        return _CHANGES, _WINDOWS
    windows = re.search(r"\b(\d+) Wechselzeitpunkt", rule or "", re.IGNORECASE)
    return int(changes[1]), int(windows[1]) if windows else None


def _instructions(bridge: Bridge) -> tuple[dict[str, str], str | None]:
    raw = bridge.get("/get", [*tactics.TACTIC, ("props", ",".join(["MentalityString", *(tactics.INSTRUCTIONS[menu] for menu in _READABLE)]))])["values"]
    ids = {menu: raw[path] for menu in _READABLE if raw.get(path := tactics.INSTRUCTIONS[menu])}
    names = values.names(bridge, list(ids.values()))
    return {menu: name for menu, number in ids.items() if (name := names.get(number))}, raw.get("MentalityString")


def _people(bridge: Bridge, now: dict[str, Any]) -> dict[Any, dict[str, Any]]:
    """Positions and the coaches' stars of the squad. Neither changes during a match, so each match asks once."""
    match = now["date"], now["team"], now["opponent"]
    if _squad.get("bridge") is not bridge or _squad.get("match") != match:
        rows, _ = squad_rows(bridge, ["UniqueId", "PositionCombinedString"])
        # The plugin allows the stars for the first team's own list only.
        first = [("root", "Human"), ("list", "Team.Players"), ("contexts", True)]
        known = [row["values"] for row in bridge.get("/get", [*first, ("props", f"UniqueId,{lineup.NOW},{lineup.LATER}")])["items"]]
        stars = {raw.get("UniqueId"): lineup.middle(raw.get(lineup.NOW)) for raw in lineup.with_stars(bridge, first, known)}
        _squad.update(bridge=bridge, match=match, people={
            raw.get("UniqueId"): {"positions": values.positions(raw.get("PositionCombinedString")), "stars": stars.get(raw.get("UniqueId"))}
            for _, raw in rows})
    return _squad["people"]


def suggest(
    now: dict[str, Any], options: dict[str, str], mentality: str | None, people: dict[Any, dict[str, Any]], planned: dict[Any, Any] | None = None,
    allowed: tuple[int, int | None] = (_CHANGES, _WINDOWS),
) -> dict[str, Any]:
    """planned is who was to replace whom by the plan made before the match, by id. allowed is limits()'s answer."""
    minute = minute_of(now["time"])
    minutes = [player["came_on"] for player in [*now["players"], *now["bench"], *now["taken_off"]] if player["came_on"] is not None]
    used, windows = len(minutes), len({*minutes} - _BREAKS)
    most, most_windows = allowed
    # In the break players can be changed even if all the times are used up.
    no_window = most_windows is not None and windows >= most_windows and now["period"] != "HalfTime"
    no_changes = "changes" if used >= most else "windows" if no_window else None
    result: dict[str, Any] = {
        "state": "ready", "changes_made": used, "changes_allowed": most, "windows_made": windows, "windows_allowed": most_windows,
        "no_changes": no_changes, "substitutions": [], "instructions": []}
    if minute is None or "Full" in (now["period"] or ""):
        return result | {"state": "over" if minute is not None else "unknown"}
    extra = "extra" in (now["period"] or "").lower()
    if not too_late(minute, extra) and not no_changes:
        result["substitutions"] = _substitutions(now, minute, people, min(_SHOWN, most - used), planned or {})
    if not too_late(minute, extra, instruction=True):
        result["instructions"] = _changes(now, minute, options, mentality)
    if minute < _EARLY and not result["substitutions"] and not result["instructions"]:
        result["state"] = "early"
    elif too_late(minute, extra) and not result["instructions"]:
        result["state"] = "late"
    return result


def too_late(minute: int, extra: bool = False, instruction: bool = False) -> bool:
    """Whether a change can't pay off any more. Extra time ends 30 minutes later."""
    return minute >= (_LATE_INSTRUCTION if instruction else _LATE_CHANGE) + (30 if extra else 0)


def minute_of(time: str | None) -> int | None:
    minute = str(time).partition(":")[0]
    return int(minute) if minute.isdecimal() else None


# Players

def _substitutions(
    now: dict[str, Any], minute: int, people: dict[Any, dict[str, Any]], most: int, planned: dict[Any, Any],
) -> list[dict[str, Any]]:
    wanted = []
    for player in now["players"]:
        # Without a position nobody can be found for the place, and it might be the goalkeeper's.
        if player.get("red_card") or not _positions(player) or "GK" in _positions(player):
            continue
        reasons, weight = _reasons(player, minute)
        if reasons:
            wanted.append((weight, player, reasons))
    wanted.sort(key=lambda item: -item[0])
    # A player who has been on already can't come back.
    free = [player for player in now["bench"] if player["came_on"] is None and player["came_off"] is None]
    found = []
    for _, player, reasons in wanted[:max(most, 0)]:
        fresh = [one for one in free if one["condition"] is not None and one["condition"] >= (player["condition"] or 0) + _FRESHER]
        fitting = [one for one in fresh if _suits(one, player, people)]
        # Who was planned for this place comes on, as long as they still help.
        best = next((one for one in fitting if one["id"] == planned.get(player["id"])), None)
        as_planned = best is not None
        best = best or max(fitting, key=lambda one: _rank(one, player, people), default=None)
        if best:
            free.remove(best)
        found.append({
            "off": {field: player.get(field) for field in ("id", "name", "position_in_possession", "condition", "rating")},
            "reasons": reasons, "on": best and _shown(best, people), "as_planned": as_planned,
            "staff": _staff_on_player(now, minute, player, best, people, as_planned)})
    return found


def _reasons(player: dict[str, Any], minute: int) -> tuple[list[str], float]:
    condition, rating = player.get("condition"), player.get("rating")
    reasons, weight = [], 0.0
    # Somebody playing outstandingly may stay on a little longer.
    limit = _EXHAUSTED if minute < 45 or (rating or 0) >= _STRONG else _TIRED
    if condition is not None and condition < limit:
        reasons.append("tired")
        weight += _TIRED - condition
    if minute >= 45 and rating is not None and rating < _WEAK:
        reasons.append("weak")
        weight += (_WEAK - rating) * 20
    # Alone a booking is a reason only late: a change is worth more than the risk before that.
    if player.get("yellow_card") and _positions(player) & _BOOKED_RISK and (reasons or minute >= 60):
        reasons.append("booked")
        weight += 3
    return reasons, weight


def _positions(player: dict[str, Any]) -> set[str]:
    return {name.split(" ")[0] for phase in ("in_possession", "out_of_possession") if (name := player.get(f"position_{phase}"))}


def _suits(one: dict[str, Any], place: dict[str, Any], people: dict[Any, dict[str, Any]]) -> int:
    """How many of the place's positions, with and without the ball, the player can play."""
    return len(people.get(one["id"], {}).get("positions", set()) & _positions(place))


def _rank(one: dict[str, Any], place: dict[str, Any], people: dict[Any, dict[str, Any]]) -> tuple[bool, float, float]:
    whole = _suits(one, place, people) == len(_positions(place))
    return whole, people.get(one["id"], {}).get("stars") or 0, one["condition"] or 0


def _shown(one: dict[str, Any], people: dict[Any, dict[str, Any]]) -> dict[str, Any]:
    return {"id": one["id"], "name": one["name"], "condition": one["condition"], "stars": people.get(one["id"], {}).get("stars")}


# The staff

def _recent(now: dict[str, Any], minute: int) -> list[dict[str, Any]]:
    return [one for one in reversed(now["advice"]) if one["minute"] is not None and minute - one["minute"] <= _RECENT]


def names(player: dict[str, Any], text: str) -> bool:
    return bool(player["name"]) and re.search(rf"(?<!\w){re.escape(player['name'])}(?!\w)", text) is not None


def _staff_on_player(
    now: dict[str, Any], minute: int, off: dict[str, Any], on: dict[str, Any] | None, people: dict[Any, dict[str, Any]],
    as_planned: bool,
) -> dict[str, Any] | None:
    """What the staff said about the same player. If they'd bring on somebody else, why the rules of thumb didn't choose them."""
    for one in _recent(now, minute):
        text = f"{one['suggestion']} {one['text'] or ''}"
        if not names(off, text):
            continue
        said = {"minute": one["minute"], "suggestion": one["suggestion"], "instead": None, "why": None}
        other = next((player for player in now["bench"] if names(player, text) and player["id"] != (on or {}).get("id")), None)
        if other and not (on and names(on, text)):
            said |= {"instead": other["name"], "why": _why_not(other, off, on, people, as_planned)}
        return said
    return None


def _why_not(
    other: dict[str, Any], off: dict[str, Any], on: dict[str, Any] | None, people: dict[Any, dict[str, Any]], as_planned: bool,
) -> str:
    if other["condition"] is None or other["condition"] < (off["condition"] or 0) + _FRESHER:
        return "not_fresher"
    if not _suits(other, off, people):
        return "position"
    if on is None:
        return "taken"  # suggested for another place already
    if as_planned:
        return "planned"
    theirs, ours = _rank(other, off, people), _rank(on, off, people)
    return "position" if theirs[0] < ours[0] else "stars" if theirs[1] < ours[1] else "condition" if theirs[2] < ours[2] else "equal"


def is_change(text: str) -> bool:
    return re.search(_CHANGE, text, re.IGNORECASE) is not None


def place_of(menu: str, option: str | None) -> int | None:
    """Where an option stands among the menu's, by our own name for it."""
    return next((i for i, (name, _) in enumerate(MENUS.get(menu, [])) if name == option), None)


def menus_in(text: str) -> dict[str, int]:
    """The menus a piece of the staff's advice is about, with the way it goes: 1 up, -1 down, 0 if it doesn't say clearly."""
    if re.search(_OPPOSITION, text, re.IGNORECASE):
        return {}
    more, less = (re.search(words, text, re.IGNORECASE) is not None for words in (_MORE, _LESS))
    way = (more - less) * (-1 if re.search(_REMOVE, text, re.IGNORECASE) else 1)
    return {menu: way for menu, words in _ABOUT.items() if re.search(words, text, re.IGNORECASE)}


def _staff_on_menus(now: dict[str, Any], minute: int, changes: list[dict[str, Any]]) -> dict[str, Any] | None:
    """What the staff said about the same menus, the opposite of a suggestion before anything else."""
    found = None
    for one in _recent(now, minute):
        text = one["suggestion"]
        about = menus_in(text)
        for change in changes:
            if change["menu"] not in about:
                continue
            said = {"minute": one["minute"], "suggestion": text, "opposite": about[change["menu"]] == -change["step"]}
            if said["opposite"]:
                return said
            found = found or said
    return found


# Team instructions

def _changes(now: dict[str, Any], minute: int, options: dict[str, str], mentality: str | None) -> list[dict[str, Any]]:
    found, taken = [], set()
    for reason, numbers, steps in _situations(now, minute, options):
        changes = []
        for menu, step in steps:
            if menu in taken:
                continue
            if menu == "mentality":
                if mentality is None:
                    continue
                changes.append({"menu": menu, "phase": None, "now": mentality, "to": "more_attacking" if step > 0 else "more_defensive", "step": step})
            elif (place := _place(menu, options)) is not None and 0 <= place + step < len(MENUS[menu]):
                changes.append({"menu": menu, "phase": "out_of_possession" if menu in _WITHOUT_BALL else "in_possession",
                                "now": MENUS[menu][place][0], "to": MENUS[menu][place + step][0], "step": step})
        if changes:
            taken |= {change["menu"] for change in changes}
            found.append({"reason": reason, "numbers": numbers, "changes": changes, "staff": _staff_on_menus(now, minute, changes)})
    return found[:_SHOWN]


def _place(menu: str, options: dict[str, str]) -> int | None:
    """Where the menu stands now. None if the game didn't say."""
    if not options.get(menu):
        return None
    middle = 0
    for index, (_, keys) in enumerate(MENUS[menu]):
        if keys is None:
            middle = index
        elif options[menu] in keys:
            return index
    return middle


def _situations(now: dict[str, Any], minute: int, options: dict[str, str]) -> list[tuple[str, dict[str, Any], list[tuple[str, int]]]]:
    """What stands out, the most important first, with the numbers behind it and the steps up or down that help."""
    ours, theirs = now["team_stats"], now["opponent_stats"]
    if now["goals_for"] is None or now["goals_against"] is None:
        return []
    lead = now["goals_for"] - now["goals_against"]
    result = {"goals_for": now["goals_for"], "goals_against": now["goals_against"]}
    men = (theirs["red_cards"] or 0) - (ours["red_cards"] or 0)
    legs = [player["condition"] for player in now["players"] if player["condition"] is not None and "GK" not in _positions(player)]
    condition = round(sum(legs) / len(legs)) if legs else None
    tired = minute >= 45 and condition is not None and condition < _TIRED + 3
    chasing = (lead < 0 and minute >= 60) or (lead <= -2 and minute >= 45)
    found: list[tuple[str, dict[str, Any], list[tuple[str, int]]]] = []

    if men < 0 and lead >= 0:
        found.append(("man_down", result, [("line_of_engagement", -1), ("pressing", -1)]))
    if chasing:
        # Pressing higher takes legs the team no longer has.
        found.append(("chasing", result, [("mentality", 1), ("tempo", 1), *([] if tired else [("line_of_engagement", 1)])]))
    elif lead == 1 and minute >= 75:
        found.append(("protect", result, [("mentality", -1), ("tempo", -1), ("defensive_transition", -1)]))
    elif lead >= 2 and minute >= 65:
        found.append(("save_legs", result, [("tempo", -1), ("pressing", -1)]))
    if men > 0 and lead <= 0:
        found.append(("man_up", result, [("width", 1), ("pressing", 1)] if not tired else [("width", 1)]))
    if tired:
        found.append(("tired_team", {"condition": condition}, [("pressing", -1)]))

    if minute < _EARLY + 5:
        return found
    numbers = {"xg": ours["xg"], "opponent_xg": theirs["xg"], "possession": ours["possession"]}
    if None in numbers.values():
        return found
    in_danger = numbers["opponent_xg"] - numbers["xg"] >= 0.6 and (theirs["shots_on_target"] or 0) >= 3 and not chasing
    if in_danger:
        # With less of the ball they get their chances on the break, into the room behind the defence.
        if numbers["possession"] >= 50:
            found.append(("countered", numbers, [("defensive_line", -1), ("defensive_transition", -1)]))
        else:
            found.append(("under_pressure", numbers, [("line_of_engagement", -1), ("defensive_line", -1)]))
    if not in_danger and minute >= 30 and numbers["possession"] >= 55 and numbers["xg"] < minute * 0.01 and lead <= 0:
        found.append(("harmless", numbers, [("tempo", 1), ("width", 1)]))
    passes = ours["pass_completion"]
    # Who plays direct on purpose loses more balls.
    if passes and passes < 72 and (ours["passes"] or 0) >= 80 and (_place("passing", options) or 0) == 2 and not chasing:
        found.append(("loose_passes", {"pass_completion": passes}, [("passing", -1)]))
    return found
