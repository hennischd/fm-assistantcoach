"""What worked in a played match, what didn't, and how the match went after each advice.

Rules of thumb of our own on numbers the game shows its manager. The page words them; here they are keys and numbers. Whether
an advice was right can't be proven from one match: only one of two ways was played. So this says how it went before and after."""

from typing import Any

from . import course, live, matches, suggestions
from .bridge import Bridge

# With fewer earlier matches an average says nothing.
_USUAL_LEAST, _USUAL_MOST = 3, 8
# An advice counts as followed within this many minutes.
_FOLLOWED = 20
# So long are the stretches compared before and after, and so long they have to be at least.
_STRETCH, _SHORT = 20, 10
# Two readings with more between them can't tell when something was changed.
_GAP = 12
# Difference in xG per half hour from which one can speak of better or worse.
_CLEAR = 0.25
# Less than this in xG per half hour is next to nothing.
_LITTLE = 0.15
# Advice to go this way in these menus is there to concede less, not to create more.
_HOLDING = {"mentality", "tempo", "pressing", "line_of_engagement", "defensive_line", "defensive_transition"}
_SHOWN = ("xg", "shots", "shots_on_target", "possession", "pass_completion", "crosses", "crosses_completed", "headers_won_percent", "corners")

_usual: dict[Any, dict[str, Any]] = {}


def analyse(bridge: Bridge, index: int | None = None) -> dict[str, Any]:
    """One played match, the latest without an index."""
    listed = matches.matches(bridge)
    if not listed["played"]:
        return {"match": None, "played": []}
    if index is None:
        index = listed["played"][-1]["match_index"]
    match = matches.match(bridge, index)
    ours, theirs = live.team_numbers(match["team_stats"]), live.team_numbers(match["opponent_stats"])
    earlier = [one for one in listed["played"] if one["match_index"] < index and not one["friendly"]][-_USUAL_MOST:]
    usual = _average(bridge, listed["team"], earlier) if len(earlier) >= _USUAL_LEAST else None
    career = bridge.get("/get", [("root", "Human"), ("props", "Name,Club.Name")])["values"]
    kept = course.matches({"manager": career.get("Name"), "club": career.get("Club.Name")})
    here = kept.get(course.key(match["date"] or "", match["opponent"]))
    result = {"goals": [match["goals_for"], match["goals_against"]], "for": ours, "against": theirs}
    return {
        "match": {field: match[field] for field in (
            "match_index", "date", "competition", "friendly", "venue", "opponent", "goals_for", "goals_against", "player_of_the_match",
            "player_of_the_match_rating", "key_findings")},
        "deserved": deserved(match["goals_for"], match["goals_against"], ours["xg"], theirs["xg"]),
        **findings(match["goals_for"], match["goals_against"], ours, theirs),
        "numbers": [{"number": name, "for": ours[name], "against": theirs[name],
                     "usual_for": usual and usual["for"][name], "usual_against": usual and usual["against"][name]} for name in _SHOWN],
        "usual_matches": len(earlier) if usual else 0,
        "players": _players(match["players"]),
        "advice": judge(here, result) if here and _belongs(here, result) else None,
        "tally": tally(kept),
        "played": [{field: one[field] for field in ("match_index", "date", "venue", "opponent", "goals_for", "goals_against")}
                   for one in reversed(listed["played"])],
    }


def _average(bridge: Bridge, team: str | None, group: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The averages of earlier matches. A played match doesn't change any more, so each is asked once."""
    found = []
    for one in group:
        known = (id(bridge), team, one["date"], one["opponent"], one["goals_for"], one["goals_against"], one["xg_for"])
        if known not in _usual:
            _usual[known] = {side: live.team_numbers(matches.stats(bridge, one["match_index"], (one["venue"] == "home") == (side == "for")))
                             for side in ("for", "against")}
        found.append(_usual[known])
    return {side: {name: matches.mean([one[side][name] for one in found]) for name in _SHOWN} for side in ("for", "against")}


def deserved(goals_for: int, goals_against: int, xg: float | None, opponent_xg: float | None) -> str | None:
    """The result against the chances."""
    if xg is None or opponent_xg is None:
        return None
    lead, edge = goals_for - goals_against, xg - opponent_xg
    # In a match with few chances a small edge can be a clear one: 1.0 to 0.5 is twice as much.
    more, both = max(xg, opponent_xg), xg + opponent_xg
    if abs(edge) < 0.5 and not (abs(edge) >= 0.3 and more >= 0.75 and more / both >= 0.62):
        if abs(lead) >= 2:
            return "closer_won" if lead > 0 else "closer_lost"
        return "even_won" if lead > 0 else "even_lost" if lead < 0 else "even_drawn"
    if edge > 0:
        return "earned" if lead > 0 else "unlucky"
    return "earned_loss" if lead < 0 else "lucky"


def findings(goals_for: int, goals_against: int, ours: dict[str, Any], theirs: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    worked: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    def note(good: bool, topic: str, **numbers: Any) -> None:
        (worked if good else failed).append({"topic": topic, "numbers": numbers})

    xg, opponent_xg = ours["xg"], theirs["xg"]
    if xg is not None and opponent_xg is not None:
        if deserved(0, 0, xg, opponent_xg) != "even_drawn":
            note(xg > opponent_xg, "chances_better" if xg > opponent_xg else "chances_worse", xg=xg, opponent_xg=opponent_xg)
        if abs(goals_for - xg) >= 1:
            note(goals_for > xg, "finishing_good" if goals_for > xg else "finishing_poor", goals=goals_for, xg=xg)
        if abs(goals_against - opponent_xg) >= 1:
            good = goals_against < opponent_xg
            note(good, "conceded_few" if good else "conceded_many", goals=goals_against, xg=opponent_xg)
        possession = ours["possession"]
        if possession is not None and possession >= 55 and xg < opponent_xg:
            note(False, "harmless", possession=possession, xg=xg, opponent_xg=opponent_xg)
        shots = ours["shots"]
        if shots and shots >= 10 and xg / shots < 0.07:
            note(False, "poor_shots", shots=shots, xg=xg)
    if ours["pass_completion"] and ours["pass_completion"] < 72:
        note(False, "loose_passes", pass_completion=ours["pass_completion"])
    # Around a quarter of all crosses usually arrives.
    for side, numbers in (("own", ours), ("opposing", theirs)):
        crosses, arrived = numbers["crosses"], numbers["crosses_completed"]
        if crosses and arrived is not None and crosses >= 10:
            share = round(100 * arrived / crosses)
            if share >= 33 or share <= 17:
                note((share >= 33) == (side == "own"), f"{side}_crosses_{'many' if share >= 33 else 'few'}", crosses=crosses, arrived=arrived, share=share)
    headers = ours["headers_won_percent"]
    if headers and (headers >= 58 or headers <= 42):
        note(headers >= 58, "headers_good" if headers >= 58 else "headers_poor", headers=headers)
    if ours["red_cards"]:
        note(False, "red_card", count=ours["red_cards"])
    return {"worked": worked, "failed": failed}


def _players(players: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    rated = sorted((one for one in players if one["rating"] is not None), key=lambda one: -one["rating"])

    def shown(group: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{field: one.get(field) for field in ("id", "name", "rating", "goals", "assists")} for one in group]

    return {"best": shown(rated[:3]), "weak": shown([one for one in reversed(rated[3:]) if one["rating"] < 6.4][:3]),
            "substitutes": shown([one for one in rated if one.get("started") is False])}


# What was advised

def _belongs(kept: dict[str, Any], result: dict[str, Any]) -> bool:
    """Not if the kept readings come from a try that was played again from an older save without the live view."""
    last = kept["readings"][-1]
    return all((last[side][name] or 0) <= (result[side][name] or 0) for side in ("for", "against") for name in ("shots", "passes")) and all(
        before <= after for before, after in zip(last["goals"], result["goals"], strict=True) if before is not None)


def judge(kept: dict[str, Any], result: dict[str, Any] | None = None) -> dict[str, Any]:
    """Each advice of the staff and each suggestion of our own: was it followed, and how did the match go before and after."""
    readings = kept["readings"]
    first, last = readings[0]["minute"], readings[-1]["minute"]
    line = [{"minute": 0, "goals": [0, 0], "for": {}, "against": {}, "set": {}}, *readings]
    # The final numbers close the last stretch if the live view was left before the final whistle.
    if result and last < 90:
        line.append({"minute": 90, "set": {}} | result)
    items = [_judged(line, kept, one | {"by": by}) for by in ("staff", "own") for one in _asked(kept, by)]
    # Matches kept by older versions still hold suggestions of our own that came too late to help.
    extra = last > 105
    items = [one for one in items if one["by"] == "staff" or not suggestions.too_late(one["minute"], extra, "menu" in one["detail"])]
    return {"from": first, "until": last, "readings": len(readings), "items": sorted(items, key=lambda one: one["minute"])}


def _asked(kept: dict[str, Any], by: str) -> list[dict[str, Any]]:
    """What was advised, in one shape: the players or the menus it is about."""
    if by == "own":
        return [{"minute": one["minute"], "text": None, "detail": {name: value for name, value in one.items() if name != "minute"},
                 "people": [one[name] for name in ("off", "on") if name in one], "menus": {one["menu"]: one["step"]} if "menu" in one else {}}
                for one in kept["own"]]
    found = []
    for one in kept["advice"]:
        text = one["suggestion"]
        people = [name for name in kept["changes"] if suggestions.names({"name": name}, text)] if suggestions.is_change(text) else []
        found.append({"minute": one["minute"], "text": text, "detail": None, "people": people,
                      "menus": {} if people else {menu: step for menu, step in suggestions.menus_in(text).items() if step}})
    return found


def _judged(line: list[dict[str, Any]], kept: dict[str, Any], asked: dict[str, Any]) -> dict[str, Any]:
    minute = asked["minute"]
    before = max((i for i, one in enumerate(line) if one["minute"] <= minute), default=0)
    after, followed = before, None
    if asked["people"]:
        moments = [moment for name in asked["people"] for moment in kept["changes"].get(name, []) if moment and minute <= moment <= minute + _FOLLOWED]
        followed = bool(moments)
        if moments:
            before = max(i for i, one in enumerate(line) if one["minute"] <= min(moments))
            after = next((i for i, one in enumerate(line) if one["minute"] >= min(moments)), None)
    elif asked["menus"]:
        turned = _turned(line, asked["menus"], before, minute)
        if turned is not None:
            followed, after = turned > 0, turned or before
            before = after - 1 if turned else before
    if followed is False:
        # Nothing changed, so the reading closest to the advice divides before from after.
        before = after = min(range(len(line)), key=lambda i: abs(line[i]["minute"] - minute))
        after = after if abs(line[after]["minute"] - minute) <= _GAP else None
    shown = {field: asked[field] for field in ("by", "minute", "text", "detail")} | {"followed": followed}
    effect = _effect(line, before, after) if followed is not None and after is not None else None
    aim = _aim(asked["menus"], line[max((i for i, one in enumerate(line) if one["minute"] <= minute), default=0)]["goals"])
    return shown | {"aim": aim, "effect": effect, "verdict": _verdict(effect, aim)}


def _aim(menus: dict[str, int], goals: list[int | None]) -> str:
    """What the advice was meant to do. Holding back while not behind is there to concede less, as is dealing with crosses."""
    behind = None not in goals and goals[0] < goals[1]
    holding = [menu == "opposing_crosses" or (menu in _HOLDING and step < 0 and not behind) for menu, step in menus.items()]
    return "concede_less" if holding and all(holding) else "balance"


def _turned(line: list[dict[str, Any]], menus: dict[str, int], start: int, minute: int) -> int | None:
    """The reading in which a menu stands further the advised way, 0 if none does, None if the game didn't say."""
    known = False
    for i in range(start + 1, len(line)):
        if line[i]["minute"] > minute + _FOLLOWED:
            break
        for menu, step in menus.items():
            places = [suggestions.place_of(menu, one["set"].get(menu)) for one in (line[start], line[i])]
            if None in places:
                continue
            known = True
            if (places[1] - places[0]) * step > 0:
                return i
    return 0 if known else None


def _effect(line: list[dict[str, Any]], before: int, after: int) -> dict[str, Any] | None:
    """xG for and against in the stretches before and after. None if one of them is too short or was not read."""
    a, b = line[before]["minute"], line[after]["minute"]
    # Not every minute was read: the reading that makes the stretch closest to its length counts.
    start = min((one for one in line[:before + 1] if _SHORT <= a - one["minute"] <= 2 * _STRETCH),
                key=lambda one: abs(a - one["minute"] - _STRETCH), default=None)
    end = min((one for one in line[after:] if _SHORT <= one["minute"] - b <= 2 * _STRETCH),
              key=lambda one: abs(one["minute"] - b - _STRETCH), default=None)
    if b - a > _GAP or start is None or end is None:
        return None
    spans = [(start, line[before]), (line[after], end)]
    found = {}
    for name, (first, last) in zip(("before", "after"), spans, strict=True):
        if last["for"].get("xg") is None or last["against"].get("xg") is None:
            return None
        minutes = last["minute"] - first["minute"]
        xg, opponent_xg = (round(last[side]["xg"] - (first[side].get("xg") or 0), 2) for side in ("for", "against"))
        found[name] = {"from": first["minute"], "until": last["minute"], "xg": xg, "opponent_xg": opponent_xg,
                       "per_half_hour": round((xg - opponent_xg) / minutes * 30, 2),
                       "conceded_per_half_hour": round(opponent_xg / minutes * 30, 2)}
    return found


def _verdict(effect: dict[str, Any] | None, aim: str) -> str:
    if effect is None:
        return "unknown"
    before, after = effect["before"], effect["after"]
    if aim == "concede_less":
        change = before["conceded_per_half_hour"] - after["conceded_per_half_hour"]
    else:
        change = after["per_half_hour"] - before["per_half_hour"]
    if abs(change) >= _CLEAR:
        return "better" if change > 0 else "worse"
    return "held" if aim == "concede_less" and after["conceded_per_half_hour"] < _LITTLE else "same"


def tally(kept: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Over all matches kept: how often it went better or worse after an advice, followed or not."""
    count = {by: {way: {"better": 0, "same": 0, "worse": 0} for way in ("followed", "ignored")} for by in ("staff", "own")}
    judged = 0
    for one in kept.values():
        try:
            items = judge(one)["items"]
        except (KeyError, TypeError, IndexError, AttributeError):  # an entry an older version wrote
            continue
        known = [item for item in items if item["verdict"] != "unknown"]
        judged += bool(known)
        for item in known:
            count[item["by"]]["followed" if item["followed"] else "ignored"]["same" if item["verdict"] == "held" else item["verdict"]] += 1
    return {"matches": judged, **count}
