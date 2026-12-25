"""The eleven for the next match: the user's tactic with the players who suit it best against this very opponent.

The index per role comes from ratings.py. On top of it count the attributes that the scouts' report asks for: a slow opponent
is a reason for quick wingers, one who is good in the air for tall centre-backs. Which finding asks what of whom, and how much
that counts, are our own guide values, not the game's. Nothing is changed in the game."""

import re
from collections import Counter
from datetime import date
from typing import Any

from . import game, opponent, planning, ratings, scouting, substitutes, tactics
from .bridge import Bridge

_KEEPER, _CENTRE, _FULL, _WING = {"GK"}, {"DC", "SW"}, {"DR", "DL", "WBR", "WBL"}, {"MR", "ML", "AMR", "AML"}
_BACK, _HOLDING, _MIDDLE, _STRIKER = _CENTRE | _FULL, {"DM"}, {"DM", "MC"}, {"ST"}
_ATTACK = _WING | {"AMC", "ST"}
# For each finding what gives it away, and which positions need what for it. Attributes go by the game's numbers, as in
# profile.py. "weak" and "strong" are attributes the report names, "style" the expected style, "formation" the expected shape.
TOPICS: dict[str, dict[str, Any]] = {
    "slow": {"weak": {39, 42}, "needs": [(_FULL | _ATTACK, [42, 39])]},
    "stiff": {"weak": {40, 41}, "needs": [(_ATTACK, [12, 40])]},
    "weak_in_the_air": {"weak": {14, 45}, "needs": [(_CENTRE | _STRIKER, [14, 45])]},
    "loose_at_the_back": {"weak": {17, 26, 34, 38}, "needs": [(_ATTACK | {"MC"}, [33, 26])]},
    "weak_tackling": {"weak": {21}, "needs": [(_ATTACK, [12, 22])]},
    "shaky_on_the_ball": {"weak": {18, 22, 23, 29, 37}, "needs": [(_ATTACK | {"MC"}, [36, 25])]},
    "unfit": {"weak": {43, 46}, "needs": [(_FULL | _WING | {"MC"}, [43, 36])]},
    "weak": {"weak": {44}, "needs": [(_STRIKER | _MIDDLE, [44, 41])]},
    "keeper_on_crosses": {"weak": {0, 1}, "needs": [(_FULL | _WING, [11]), (_STRIKER, [14, 45])]},
    "keeper_on_shots": {"weak": {4, 6, 10}, "needs": [(_ATTACK, [13])]},
    "fast": {"strong": {39, 42}, "needs": [(_BACK, [42, 39, 34])]},
    "strong_in_the_air": {"strong": {14, 45}, "needs": [(_KEEPER, [0, 1]), (_CENTRE | _HOLDING, [14, 45])]},
    "physical": {"strong": {44}, "needs": [(_CENTRE | _MIDDLE | _STRIKER, [44, 41])]},
    "wide_play": {"strong": {11}, "style": r"flügel|wing", "needs": [(_KEEPER, [0, 1]), (_FULL, [17, 21, 42]), (_CENTRE, [14, 45])]},
    "set_pieces": {"strong": {16, 20, 24}, "needs": [(_CENTRE | _HOLDING | _STRIKER, [14, 45])]},
    "tight_at_the_back": {"strong": {17, 21, 34, 38}, "needs": [(_ATTACK, [33, 22])]},
    "dribblers": {"strong": {12, 31, 40}, "needs": [(_BACK | _HOLDING, [21, 34])]},
    "playmakers": {"strong": {18, 22, 23, 28}, "style": r"tiki|ballbesitz|possession", "needs": [(_MIDDLE, [34, 26, 36])]},
    "pressing": {"strong": {25, 36, 43}, "style": r"gegenpress", "needs": [(_BACK | _MIDDLE, [23, 18, 37])]},
    "finishers": {"strong": {13, 33}, "needs": [(_KEEPER, [6, 10]), (_CENTRE, [17, 38, 34])]},
    "long_shots": {"strong": {15}, "needs": [(_KEEPER, [6, 4]), (_MIDDLE, [34, 36])]},
    "counters": {"style": r"konter|counter", "needs": [(_BACK, [42, 34]), (_HOLDING, [34, 26])]},
    "long_balls": {"style": r"lange bälle|route one", "needs": [(_CENTRE | _HOLDING, [14, 45])]},
    "sits_deep": {"style": r"catenaccio|bus", "formation": r"^5-", "needs": [(_ATTACK | {"MC"}, [33, 28])]},
    "two_strikers": {"formation": r"-2\b(?!-)", "needs": [(_CENTRE, [17, 34, 38])]},
}
# Where the report words an attribute differently from the profile. The names themselves come from the game, in its language.
_WORDINGS = {
    r"sprungkraft|jumping": 45, r"zweikampfführung": 21, r"passspiel": 18, r"kopfballspiel|kopfballstark|in the air": 14, r"manndeckung|deckungsverhalten": 17,
    r"hart arbeitend\w*|hard.working": 36,
    r"flair": 31, r"zweiten reihe|long range": 15, r"physisch stärk\w*|physically strong\w*": 44, r"ecken?|corners": 24, r"strafraumkontrolle": 1,
}
# How much of what the report asks for goes into a player's value, and the most it can move them, in points of the index.
_SHARE, _MOST = 0.25, 8
_SOLID = 60
# Whoever holds the place keeps it unless somebody is better by more than this.
_NOISE = 2
# A star is worth twenty points of the index.
_STAR = 20
# What a reason has to show: attribute points better on average, or points of the index, and what is good for a starter who stays.
_BETTER, _CLEAR, _GOOD = 1, 3, 13
_REASONS = 2
# Fewer chances than this say nothing about a shape.
_MINUTES, _CHANCES = 90, 3


def suggest(bridge: Bridge) -> dict[str, Any]:
    report = opponent.report(bridge)
    # The ratings may be a few minutes old, but not who is set up now and who is fit.
    rated, tactic, states = ratings.recent(bridge), tactics.managed_tactic(bridge), planning.squad_state(bridge)
    topics = _topics(report, rated["attribute_names"])
    days = _days_until(game.status(bridge).get("game_date"), report["date"])
    players = [one for one in rated["players"] if one["id"] in states]
    known = {one["id"]: one for one in players}
    places = [_Place(slot, topics) for slot in tactic["lineup"]]

    def value(player: dict[str, Any], place: "_Place") -> dict[str, Any] | None:
        index = place.index(player)
        if index is None:
            return None
        parts = {"index": index, "against": place.against(player), "shape": _shape(states[player["id"]], days)}
        return parts | {"total": sum(parts.values())}

    fit = [one for one in players if states[one["id"]]["available"]]
    worth = [[(found := value(one, place)) and found["total"] + (_NOISE if one["id"] == place.holder else 0) for place in places] for one in fit]
    chosen = [None if at is None else fit[at] for at in _assign(worth, len(places))]

    set_up = {place.holder: place for place in places}
    names, starting = rated["attribute_names"], {one["id"] for one in chosen if one}
    eleven = []
    for place, player in zip(places, chosen, strict=True):
        before = known.get(place.holder)
        stays = player is not None and player["id"] == place.holder
        now = value(player, place) if player else None
        then = value(before, place) if before else None
        spare = [(option["total"], one, option) for one in fit if one["id"] not in starting and (option := value(one, place))]
        _, second, option = max(spare, key=lambda item: item[0], default=(None, None, None))
        state = states[before["id"]] if before else {"available": True}
        out = None if state["available"] else "injured" if state["injured"] else "away" if state["loaned_out"] else "banned"
        eleven.append({
            **{field: place.slot[field] for phase in ratings.PHASES for field in (f"position_{phase}", f"role_{phase}")},
            "id": player and player["id"], "name": player and player["name"], "changed": player is not None and not stays,
            "moved_from": set_up[player["id"]].slot["position_in_possession"] if player and not stays and player["id"] in set_up else None,
            **_shown(now),
            "instead_of": None if stays else {"id": place.holder, "name": place.slot["name"], "out": out, **_shown(then)},
            # The best of those who don't start, to show how close it is.
            "next_in_line": second and {"id": second["id"], "name": second["name"], **_shown(option)},
            "reasons": _strengths(player, second, now, option, place, names) if stays else _reasons(player, before, now, then, place, names, out is not None),
        })
    both = [(row, row if not row["changed"] else row["instead_of"]) for row in eleven]
    changes = substitutes.plan(
        list(zip(places, chosen, strict=True)), [one for one in fit if one["id"] not in starting], states, days,
        substitutes.next_match(bridge, report["date"]), value)
    substitutes.remember(report["date"], report["opponent"], changes)
    comparable = all(new["total"] is not None and old["total"] is not None for new, old in both)
    return {
        **{field: report[field] for field in ("opponent", "date", "venue")},
        "tactic": tactic["name"], **{f"formation_{phase}": tactic[f"formation_{phase}"] for phase in ratings.PHASES},
        "topics": [{"topic": name, "evidence": found["evidence"], "needs": [
            {"positions": sorted(positions), "attributes": [_named(number, names) for number in numbers]}
            for positions, numbers in TOPICS[name]["needs"]]} for name, found in topics.items()],
        "lineup": eleven,
        # Who comes on later and for whom, from this eleven.
        "substitutions": changes,
        "changes": sum(row["changed"] for row in eleven),
        # What the change is worth on average, if every place has a value before and after.
        "average": round(sum(new["total"] for new, _ in both) / len(both), 1) if comparable else None,
        "average_now": round(sum(old["total"] for _, old in both) / len(both), 1) if comparable else None,
        "left_out": [{"id": one["id"], "name": one["name"], "reason": "injured" if states[one["id"]]["injured"] else "banned"}
                     for one in players if not states[one["id"]]["available"] and not states[one["id"]]["loaned_out"]],
        "formations_against_them": _formations(report["formations"]["faced"]["in_possession"], tactic),
        "roles_without_attributes": rated["roles_without_attributes"],
    }


class _Place:
    def __init__(self, slot: dict[str, Any], topics: dict[str, dict[str, Any]]):
        self.slot, self.holder = slot, slot["id"]
        self.position = (slot["position_in_possession"] or "").split(" ")[0]
        self.wanted = [(phase, spot.split(" ")[0], slot[f"role_{phase}"]) for phase in ratings.PHASES if (spot := slot[f"position_{phase}"])]
        # Topic -> the attributes it asks of this place.
        self.asked = {name: numbers for name in topics for positions, numbers in TOPICS[name]["needs"] if self.position in positions}
        self.weights = Counter(number for numbers in self.asked.values() for number in numbers)

    def index(self, player: dict[str, Any]) -> float | None:
        """The mean of both phases, None for those who can't play here."""
        roles = {(entry["phase"], entry["position"], entry["role"]): entry["index"] for entry in player["roles"]}
        found = [roles.get(key) for key in self.wanted]
        return None if not found or None in found else sum(found) / len(found)

    def against(self, player: dict[str, Any]) -> float:
        known = [(value, weight) for number, weight in self.weights.items() if (value := _value(player, number)) is not None]
        if not known:
            return 0
        average = sum(value * weight for value, weight in known) / sum(weight for _, weight in known)
        return max(-_MOST, min(_MOST, (average * 5 - _SOLID) * _SHARE))


def _topics(report: dict[str, Any], names: dict[int, str]) -> dict[str, dict[str, Any]]:
    """The findings of the report we know something to do about, each with the sentences or facts behind it."""
    said = {side: [(text, _attributes(text, names)) for text in report[key]] for side, key in (("weak", "weaknesses"), ("strong", "strengths"))}
    style, formation = report["expected_style"] or "", report["expected_formation"] or ""
    result = {}
    for name, topic in TOPICS.items():
        evidence = [{"kind": side, "text": text} for side in said for text, found in said[side] if found & topic.get(side, set())]
        if "style" in topic and re.search(topic["style"], style, re.IGNORECASE):
            evidence.append({"kind": "style", "text": style})
        if "formation" in topic and re.search(topic["formation"], formation.split(" ")[0]):
            evidence.append({"kind": "formation", "text": formation})
        if evidence:
            result[name] = {"evidence": evidence}
    return result


def _attributes(sentence: str, names: dict[int, str]) -> set[int]:
    # In brackets the report says which of the user's own players could help.
    text = re.sub(r"\([^)]*\)", "", sentence).replace("-", " ")
    patterns = [(re.escape(name.replace("-", " ")), number) for number, name in names.items() if name] + list(_WORDINGS.items())
    return {number for pattern, number in patterns if re.search(rf"\b(?:{pattern})\b", text, re.IGNORECASE)}


def _value(player: dict[str, Any], number: int) -> float | None:
    return scouting.middle(player["attributes"].get(number))


def _mean(player: dict[str, Any], numbers: list[int]) -> float | None:
    found = [value for number in numbers if (value := _value(player, number)) is not None]
    return sum(found) / len(found) if len(found) == len(numbers) else None


def _named(number: int, names: dict[int, str]) -> dict[str, Any]:
    return {"attribute_id": number, "name": names.get(number)}


def _strengths(
    player: dict[str, Any], second: dict[str, Any] | None, now: dict[str, Any], option: dict[str, Any] | None, place: _Place, names: dict[int, str],
) -> list[dict[str, Any]]:
    """What speaks for a starter who stays: being good at what the opponent asks for, or suiting the roles better than the next."""
    found = [(average, name, numbers) for name, numbers in place.asked.items() if (average := _mean(player, numbers)) is not None and average >= _GOOD]
    if found:
        _, name, numbers = max(found, key=lambda item: item[0])
        return [{"kind": "topic", "topic": name, "attributes": [_named(number, names) | {"value": player["attributes"][number]} for number in numbers]}]
    return _better_index(now, second, option)


def _reasons(
    player: dict[str, Any] | None, before: dict[str, Any] | None, now: dict[str, Any] | None, then: dict[str, Any] | None, place: _Place,
    names: dict[int, str], out: bool,
) -> list[dict[str, Any]]:
    """Why somebody else plays here. What doesn't speak for them isn't dressed up as a reason."""
    if player is None or before is None or now is None:
        return []
    better = []
    for name, numbers in place.asked.items():
        new, old = _mean(player, numbers), _mean(before, numbers)
        if new is not None and old is not None and new - old >= _BETTER:
            better.append((new - old, name, [number for number in numbers if _value(player, number) > _value(before, number)]))
    better.sort(key=lambda item: -item[0])
    reasons: list[dict[str, Any]] = []
    # Two findings that ask for the same attributes are one reason.
    told: set[int] = set()
    for _, name, numbers in better:
        if len(reasons) == _REASONS or told >= set(numbers):
            continue
        told |= set(numbers)
        reasons.append({"kind": "topic", "topic": name, "attributes": [
            _named(number, names) | {"value": player["attributes"][number], "instead": before["attributes"][number]} for number in numbers]})
    if then is None:
        return [*reasons, {"kind": "position", "than": before["name"]}]
    reasons += _better_index(now, before, then)
    # Of somebody who is injured or banned nobody needs to hear that they lack fitness.
    if not out and now["shape"] - then["shape"] >= _CLEAR:
        reasons.append({"kind": "shape", "than": before["name"]})
    return reasons


def _better_index(now: dict[str, Any], other: dict[str, Any] | None, then: dict[str, Any] | None) -> list[dict[str, Any]]:
    if other is None or then is None or round(now["index"]) - round(then["index"]) < _CLEAR:
        return []
    return [{"kind": "index", "value": round(now["index"]), "instead": round(then["index"]), "than": other["name"]}]


def _shown(value: dict[str, Any] | None) -> dict[str, Any]:
    return {name: None if value is None else round(value[name], 1) for name in ("index", "against", "shape", "total")}


def _shape(state: dict[str, Any], days: int | None) -> float:
    """What missing fitness costs, in points of the index."""
    tired = planning.tired(state) if days is None or days <= substitutes.TIRED_FOR else 0
    return (tired + planning.rusty(state)) * _STAR


def _days_until(today: str | None, match: str | None) -> int | None:
    try:
        return (date.fromisoformat(str(match)[:10]) - date.fromisoformat(str(today)[:10])).days
    except ValueError:
        return None


def _formations(faced: list[dict[str, Any]], tactic: dict[str, Any]) -> dict[str, Any] | None:
    """How many big chances others had against this opponent, by the shape they attacked in: the user's own and the best one."""
    rated = [{"formation": item["formation"], "minutes": item["minutes"], "chances_per_90": round((item["chances"] or 0) * 90 / item["minutes"], 1)}
             for item in faced if item["formation"] and (item["minutes"] or 0) >= _MINUTES and (item["chances"] or 0) >= _CHANCES]
    if not rated:
        return None
    # The game counts the lines of the same shape differently here and there, while a tactic's name starts with the one used here.
    names = (tactic["formation_in_possession"], *re.findall(r"^[^(–]+", tactic["name"] or ""))
    own = next((item for item in rated if item["formation"] in [str(name).strip() for name in names]), None)
    return {"own": own, "best": max(rated, key=lambda item: item["chances_per_90"])}


def _assign(worth: list[list[float | None]], count: int) -> list[int | None]:
    """For each place the number of the player, so that the sum is highest: every place filled comes first."""
    best: dict[int, tuple[float, tuple[tuple[int, int], ...]]] = {0: (0, ())}
    for number, values in enumerate(worth):
        found = dict(best)
        for taken, (total, picks) in best.items():
            for place, value in enumerate(values):
                if value is None or taken >> place & 1:
                    continue
                key, reached = taken | 1 << place, total + 1000 + value
                if key not in found or reached > found[key][0]:
                    found[key] = reached, (*picks, (place, number))
        best = found
    picked = dict(max(best.values(), key=lambda item: item[0])[1])
    return [picked.get(place) for place in range(count)]
