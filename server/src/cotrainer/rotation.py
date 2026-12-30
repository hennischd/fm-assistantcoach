"""Who should play and who should rest over the next matches, so that nobody is worn out.

The next match is the eleven of matchup.py with the changes of substitutes.py. For those after it the minutes are added up match
by match: who has too many behind them makes way, if somebody good enough is there. From when on minutes are too many, how much
weaker a stand-in may be and which match counts more are our own rules of thumb, not the game's. The result holds codes and
numbers; the page words them. Nothing is changed in the game."""

import re
from datetime import date, timedelta
from typing import Any

from . import game, league, matches, matchup, planning, ratings, substitutes, tactics, talents, workload
from .bridge import Bridge, BridgeError

PLANS = ["start", "early", "rest", "comes_on", "bench", "injured", "maybe_back", "back", "banned", "international", "trial", "ineligible"]
REASONS = ["minutes", "short_break", "saved_for", "condition", "game_risk", "sharpness", "stamina", "talent"]
IMPORTANCE = ["low", "normal", "high"]
WHY = ["friendly", "rival", "league", "cup", "unknown"]
MOST = 4
# The days the game counts minutes over.
_WINDOW = 14
# Points of the index a stand-in may lack, by how much the match counts, and how many more if the load is very high.
_WEAKER = {"low": 20, "normal": 10, "high": 5}
_WEAKER_IF_WORN = 5
# The same for a talent who only needs matches while the starter is fresh.
_WEAKER_TALENT = {"low": 15, "normal": 5, "high": 0}
# A team that changes everywhere at once doesn't play together any more.
_CHANGES = {"low": 6, "normal": 4, "high": 2}
# When the most worn starters come off. As in the change plan, one of the usual five changes stays free.
_OFF = [substitutes.EARLY] * 2 + [substitutes.LATE] * 2
# A table says something after so many matches, and so many points apart two clubs are after the same thing.
_ENOUGH_MATCHES, _RIVAL = 5, 3
_DAYS = {"tag": 1, "day": 1, "woche": 7, "week": 7, "monat": 30, "month": 30}

Player = dict[str, Any]


def rotation(bridge: Bridge) -> dict[str, Any]:
    """The plan for up to MOST matches, by match and by player. unreadable names what the game didn't answer."""
    unreadable: list[str] = []
    first = matchup.suggest(bridge)
    season = matches.matches(bridge)
    today = _day(game.status(bridge).get("game_date") or first["date"])
    fixtures = _fixtures(bridge, first, season, today, unreadable)
    try:
        needy = {one["id"] for one in talents.talents(bridge)["players"] if "play" in one["steps"]}
    except BridgeError:
        needy = set()
        unreadable.append("talents")
    states = planning.squad_state(bridge)
    people = [one for one in ratings.recent(bridge)["players"] if one["id"] in states and not states[one["id"]]["loaned_out"]]
    places = [matchup.Place(slot, {}) for slot in tactics.managed_tactic(bridge)["lineup"]]
    plan = _Plan(people, states, places, fixtures, needy, _past(states, season["played"], today))
    plan.next_match(first)
    for number in range(1, len(fixtures)):
        plan.later_match(number)
    return {
        "game_date": today.isoformat(), "matches": plan.matches, "players": plan.overview(), "calm": plan.calm(), "unreadable": unreadable,
        "guide": {"many_minutes": workload.MANY_MINUTES, "many_before_short_break": substitutes.MANY_BEFORE_SHORT_BREAK,
                  "short_break": workload.SHORT_BREAK, "weaker": _WEAKER, "changes": _CHANGES}}


class _Plan:
    def __init__(
        self, people: list[Player], states: dict[Any, dict[str, Any]], places: list[matchup.Place], fixtures: list[dict[str, Any]],
        needy: set[Any], minutes: dict[Any, list[tuple[date, float]]],
    ):
        self.people, self.states, self.places, self.fixtures = people, states, places, fixtures
        # Talents who need matches, until the plan has given them a start.
        self.needy = needy
        self.talents = set(needy)
        # Who played how long on which day, really and as planned.
        self.minutes = minutes
        self.usual: list[Any] = []
        self.matches: list[dict[str, Any]] = []
        self.cells: list[dict[Any, dict[str, Any]]] = []

    def next_match(self, first: dict[str, Any]) -> None:
        """Takes over what the page already suggests for the next opponent."""
        rests, early = [], []
        for row in first["lineup"]:
            before = row["instead_of"]
            # Who only moves to another place still plays.
            if before and before["id"] in self.states and not before["out"] and all(other["id"] != before["id"] for other in first["lineup"]):
                if reasons := self._strain(before["id"], 0, row["position_in_possession"]):
                    rests.append(_who(before, row["position_in_possession"], before["total"]) | {
                        "reasons": reasons, "instead": row["id"] and _who(row, None, row["total"]) | {"talent": row["id"] in self.talents}})
        changes = first["substitutions"]
        for change in changes["changes"]:
            if change["reasons"]:
                early.append(_who(change["off"], change["off"]["position"], change["off"]["points"]) | {
                    "minute": change["minute"], "on": {field: change["on"][field] for field in ("id", "name")}, "reasons": change["reasons"]})
        for one in changes["without_cover"]:
            early.append(_who(one["off"], one["off"]["position"], one["off"]["points"]) | {"minute": None, "on": None, "reasons": one["reasons"]})
        played = {row["id"]: 90 for row in first["lineup"] if row["id"]}
        for change in changes["changes"]:
            played[change["off"]["id"]] = change["minute"]
            played[change["on"]["id"]] = 90 - change["minute"]
        self.usual = [row["id"] for row in first["lineup"]]
        lineup = [_who(row, row["position_in_possession"], row["total"]) | {"talent": row["id"] in self.talents} for row in first["lineup"]]
        self._close(0, lineup, rests, early, played)

    def later_match(self, number: int) -> None:
        fixture = self.fixtures[number]
        level = fixture["importance"]["level"]
        fit = [one for one in self.people if self._absence(one["id"], number) is None]
        worth = [[None if (total := self._value(one, place, number)) is None else total + (matchup.NOISE if one["id"] == usual else 0)
                  for place, usual in zip(self.places, self.usual, strict=True)] for one in fit]
        eleven = [None if at is None else fit[at] for at in matchup.assign(worth, len(self.places))]
        rests: list[dict[str, Any]] = []
        early: list[dict[str, Any]] = []
        # Worn as well, but there are only so many changes in a match.
        worn_too: list[dict[str, Any]] = []
        changed: set[int] = set()

        def swap(at: int, on: Player, reasons: list[dict[str, Any]]) -> None:
            off, place = eleven[at], self.places[at]
            rests.append(_who(off, place.slot["position_in_possession"], self._value(off, place, number)) | {
                "reasons": reasons, "instead": _who(on, None, self._value(on, place, number)) | {"talent": on["id"] in self.talents}})
            eleven[at] = on
            changed.add(at)

        worn = [(at, reasons) for at, (place, one) in enumerate(zip(self.places, eleven, strict=True))
                if one and (reasons := self._strain(one["id"], number, place.position))]
        worn.sort(key=lambda item: -self.load(eleven[item[0]]["id"], number))
        for at, reasons in worn:
            one, place = eleven[at], self.places[at]
            allowed = _WEAKER[level] + (_WEAKER_IF_WORN if self.load(one["id"], number) >= workload.VERY_MANY_MINUTES else 0)
            taken = {player["id"] for player in [*eleven, *rests] if player}
            on = self._stand_in(place, self._value(one, place, number) - allowed, [other for other in fit if other["id"] not in taken], number) if len(rests) < _CHANGES[level] else None
            if on:
                swap(at, on, reasons)
            else:
                tired = _who(one, place.slot["position_in_possession"], self._value(one, place, number)) | {"reasons": reasons}
                if len(early) < len(_OFF):
                    early.append(tired | {"minute": _OFF[len(early)], "on": None})
                else:
                    worn_too.append(tired)
                changed.add(at)

        # Talents who still wait for a start, where they are missed least.
        starting = {one["id"] for one in [*eleven, *rests] if one}
        for talent in [one for one in fit if one["id"] in self.needy and one["id"] not in starting]:
            if len(rests) >= _CHANGES[level] or self._strain(talent["id"], number, None):
                continue
            options = [(mine - now, at) for at, place in enumerate(self.places)
                       if at not in changed and eleven[at] and eleven[at]["id"] not in self.talents and (place.position != "GK" or level == "low")
                       and (mine := self._value(talent, place, number)) is not None and (now := self._value(eleven[at], place, number)) is not None]
            gap, at = max(options, default=(None, None))
            if gap is not None and gap >= -_WEAKER_TALENT[level]:
                swap(at, talent, [{"code": "talent", "name": talent["name"]}])

        relieved = {one["id"]: one["minute"] for one in early}
        lineup = [_who(one, place.slot["position_in_possession"], self._value(one, place, number)) | {"talent": bool(one) and one["id"] in self.talents}
                  for place, one in zip(self.places, eleven, strict=True)]
        self._close(number, lineup, rests, early, {one["id"]: relieved.get(one["id"], 90) for one in eleven if one}, worn_too)

    def load(self, player_id: Any, number: int) -> int:
        """Minutes in the 14 days before the match, played and planned."""
        fixture = self.fixtures[number]
        day = fixture["day"]
        # Close to today the game's own sum holds, as in the change plan and the workload check.
        if number == 0 and fixture["days_from_today"] <= substitutes.MINUTES_FOR:
            return self.states[player_id].get("minutes_14_days") or 0
        return round(sum(minutes for when, minutes in self.minutes.get(player_id, []) if day - timedelta(days=_WINDOW) <= when < day))

    def calm(self) -> dict[str, Any] | None:
        """Why nobody has to rest, in figures. None if somebody has to, or if there is only one match."""
        later = self.matches[1:]
        forced = any(reason["code"] != "talent" for match in self.matches for one in match["rests"] for reason in one["reasons"])
        if not later or forced or any(match["early"] for match in later):
            return None
        shortest = min(match["days"] for match in later)
        limit = substitutes.MANY_BEFORE_SHORT_BREAK if shortest < workload.SHORT_BREAK else workload.MANY_MINUTES
        most = max((self.cells[number][one["id"]]["minutes_before"] for number, match in enumerate(self.matches) for one in match["lineup"]
                    if one["id"] in self.cells[number] and one["position"] != "GK"), default=0)
        return {"days": shortest, "most_minutes": most, "limit": limit} if most < limit else None

    def overview(self) -> list[dict[str, Any]]:
        """A line for everyone who has a part in the plan: the starters of the next match first."""
        shown = {number for cells in self.cells for number, cell in cells.items() if cell["plan"] in ("start", "early", "rest", "comes_on", "back")} | self.talents
        order = {number: at for at, number in enumerate(self.usual)}
        rows = [{
            "id": one["id"], "name": one["name"], "talent": one["id"] in self.talents,
            "plans": [cells[one["id"]] for cells in self.cells]} for one in self.people if one["id"] in shown]
        starts = {row["id"]: sum(cell["plan"] in ("start", "early") for cell in row["plans"]) for row in rows}
        return sorted(rows, key=lambda row: (order.get(row["id"], len(order)), -starts[row["id"]], row["name"]))

    def _close(
        self, number: int, lineup: list[dict[str, Any]], rests: list[dict[str, Any]], early: list[dict[str, Any]], played: dict[Any, int],
        worn_too: list[dict[str, Any]] | None = None,
    ) -> None:
        fixture = self.fixtures[number]
        starting, resting, relieved = ({one["id"] for one in group} for group in (lineup, rests, early))
        cells, out, back = {}, [], []
        for one in self.people:
            absence = self._absence(one["id"], number)
            plan = ("early" if one["id"] in relieved else "start") if one["id"] in starting else "rest" if one["id"] in resting else (
                "comes_on" if one["id"] in played else absence or "bench")
            cells[one["id"]] = {"plan": plan, "minutes_before": self.load(one["id"], number)}
            entry = {"id": one["id"], "name": one["name"]}
            if plan == "back":
                back.append(entry)
            elif plan in ("injured", "maybe_back", "banned", "international", "trial", "ineligible"):
                out.append(entry | {"reason": plan, "expected_absence": self.states[one["id"]].get("expected_absence") if plan in ("injured", "maybe_back") else None})
        self.cells.append(cells)
        for player_id, minutes in played.items():
            self.minutes.setdefault(player_id, []).append((fixture["day"], minutes))
        self.needy -= starting
        self.matches.append({
            **{field: value for field, value in fixture.items() if field != "day"}, "avoid": self._avoid(cells) if number == 0 else [], "lineup": lineup, "rests": rests, "early": early, "worn_too": worn_too or [],
            "out": out, "back": back})

    def _avoid(self, cells: dict[Any, dict[str, Any]]) -> list[dict[str, Any]]:
        """Who isn't in the plan for the next match and shouldn't come on either, because they are worn themselves."""
        positions = {place.holder: place.position for place in self.places}
        found = [(one, reasons) for one in self.people if cells[one["id"]]["plan"] == "bench"
                 and "GK" not in {positions.get(one["id"]), *(role["position"] for role in one["roles"])}
                 and (reasons := self._strain(one["id"], 0, None))]
        found.sort(key=lambda item: -self.load(item[0]["id"], 0))
        return [{"id": one["id"], "name": one["name"], "reasons": reasons} for one, reasons in found]

    def _value(self, player: Player, place: matchup.Place, number: int) -> float | None:
        index = place.index(player)
        return None if index is None else index + matchup.shape(self.states[player["id"]], self.fixtures[number]["days_from_today"])

    def _stand_in(self, place: matchup.Place, least: float, spare: list[Player], number: int) -> Player | None:
        """The best of the spare players, neither worn themselves nor too weak."""
        options = []
        for one in spare:
            total = self._value(one, place, number)
            if total is None or total < least or self._strain(one["id"], number, place.position):
                continue
            wants = one["id"] in self.needy or substitutes.needs_practice(self.states[one["id"]]) and not self._started(one["id"])
            options.append((total + (substitutes.PRACTICE if wants else 0), one))
        return max(options, key=lambda option: option[0], default=(None, None))[1]

    def _started(self, player_id: Any) -> bool:
        return any(one["id"] == player_id for match in self.matches for one in match["lineup"])

    def _strain(self, player_id: Any, number: int, position: str | None) -> list[dict[str, Any]]:
        """Why somebody should rest in this match. A keeper hardly runs."""
        if (position or "").split(" ")[0] == "GK":
            return []
        state, fixture, minutes = self.states[player_id], self.fixtures[number], self.load(player_id, number)
        after = self.fixtures[number + 1] if number + 1 < len(self.fixtures) else None
        saved = after and after["short"] and IMPORTANCE.index(after["importance"]["level"]) > IMPORTANCE.index(fixture["importance"]["level"])
        risk = state.get("injury_risk_reason") if fixture["days_from_today"] <= substitutes.MINUTES_FOR else None
        reasons: list[dict[str, Any]] = []
        # The game's risk factor may just as well name a lack of match practice, so it counts only on top of minutes.
        if minutes >= (substitutes.MANY_BEFORE_SHORT_BREAK if fixture["short"] or saved or risk else workload.MANY_MINUTES):
            reasons.append({"code": "minutes", "minutes": minutes})
            if fixture["short"]:
                reasons.append({"code": "short_break", "days": fixture["days"]})
            if saved:
                reasons.append({"code": "saved_for", "opponent": after["opponent"], "days": after["days"]})
            if risk:
                reasons.append({"code": "game_risk", "text": risk})
        condition = state["condition"]
        if fixture["days_from_today"] <= substitutes.TIRED_FOR and condition is not None and condition < workload.TIRED:
            reasons.append({"code": "condition", "condition": condition})
        return reasons

    def _absence(self, player_id: Any, number: int) -> str | None:
        """Why somebody can't start in this match, None if they can."""
        state, fixture = self.states[player_id], self.fixtures[number]
        names = {one["competition"] for one in self.fixtures}
        for ban in state.get("bans") or []:
            # A ban for a competition we don't recognise may hold for all of them.
            holds = [one["competition"] == ban["scope"] or ban["scope"] not in names for one in self.fixtures]
            if holds[number] and (ban["matches_remaining"] is None or sum(holds[:number]) < ban["matches_remaining"]):
                return "banned"
        # The game's word holds for the next match. After it only who is away longer or on trial surely misses out.
        if number == 0 and state.get("not_eligible"):
            return state["not_eligible"]
        if number and (state.get("away_until") or "") >= fixture["date"][:10]:
            return "international"
        if number and state.get("trialist") and fixture["importance"]["why"] != "friendly":
            return "trial"
        if not state["injured"]:
            return None
        longest, shortest = longest_absence(state.get("expected_absence")), state.get("shortest_absence_days")
        ready = [longest is not None and one["days_from_today"] >= longest for one in self.fixtures]
        if ready[number]:
            # The first match after an injury isn't one to start in.
            return "back" if number == 0 or not ready[number - 1] else None
        return "maybe_back" if shortest is not None and fixture["days_from_today"] >= shortest else "injured"


def longest_absence(text: str | None) -> int | None:
    """21 from "9 Tage - 3 Wochen": the upper end of the time still to go, in days. None in a language we can't read."""
    found = re.findall(r"(\d+)\s*(" + "|".join(_DAYS) + ")", (text or "").lower())
    return int(found[-1][0]) * _DAYS[found[-1][1]] if found else None


def _fixtures(bridge: Bridge, first: dict[str, Any], season: dict[str, Any], today: date, unreadable: list[str]) -> list[dict[str, Any]]:
    """The next match and those after it, with the days between them and how much each counts."""
    friendly = {(one["date"][:10], one["opponent"]): one["friendly"] for one in season["upcoming"] if one["date"]}
    friendlies = {one["competition"] for one in [*season["played"], *season["upcoming"]] if one["friendly"]}
    try:
        coming = [{"date": one["date"], "competition": one["competition"], "venue": "home" if one["home"] == season["team"] else "away",
                   "opponent": one["away"] if one["home"] == season["team"] else one["home"]} for one in league.next_matches(bridge)]
    except BridgeError:
        # The season's list holds three.
        coming = [{field: one[field] for field in ("date", "competition", "venue", "opponent")} for one in season["upcoming"]]
    coming = sorted((one for one in coming if one["date"]), key=lambda one: one["date"])
    start = _day(first["date"])
    same = next((one for one in coming if _day(one["date"]) == start), {"competition": None})
    row = [{field: first[field] for field in ("date", "opponent", "venue")} | {"competition": same["competition"]},
           *(one for one in coming if _day(one["date"]) > start)][:MOST]
    try:
        name, table = league.league_name(bridge), {one["team"]: one for one in league.table(bridge)["table"]}
    except BridgeError:
        name, table = None, {}
        unreadable.append("table")
    last = max((_day(one["date"]) for one in season["played"] if one["date"]), default=None)
    result = []
    for one in row:
        day = _day(one["date"])
        days = (day - last).days if last else None
        is_friendly = friendly.get((one["date"][:10], one["opponent"]), one["competition"] in friendlies)
        result.append(one | {
            "day": day, "days_from_today": (day - today).days, "days": days, "short": days is not None and days < workload.SHORT_BREAK,
            "importance": _importance(one, is_friendly, name, table, season["team"])})
        last = day
    return result


def _importance(fixture: dict[str, Any], friendly: bool, name: str | None, table: dict[str, dict[str, Any]], team: str | None) -> dict[str, str]:
    if friendly:
        return {"level": "low", "why": "friendly"}
    if name is None or fixture["competition"] is None:
        return {"level": "normal", "why": "unknown"}
    if fixture["competition"] != name:
        # Whether a cup counts more than the league is for the manager to say.
        return {"level": "normal", "why": "cup"}
    us, them = table.get(team), table.get(fixture["opponent"])
    if us and them and min(us["played"], them["played"]) >= _ENOUGH_MATCHES and abs(us["points"] - them["points"]) <= _RIVAL:
        return {"level": "high", "why": "rival"}
    return {"level": "normal", "why": "league"}


def _past(states: dict[Any, dict[str, Any]], played: list[dict[str, Any]], today: date) -> dict[Any, list[tuple[date, float]]]:
    """The game only gives the sum of 14 days. Spread evenly over the matches of these days, it runs out bit by bit."""
    days = [day for one in played if one["date"] and today - timedelta(days=_WINDOW) <= (day := _day(one["date"])) <= today] or [today]
    return {number: [(day, minutes / len(days)) for day in days] for number, state in states.items() if (minutes := state.get("minutes_14_days"))}


def _who(player: dict[str, Any] | None, position: str | None, points: float | None) -> dict[str, Any]:
    return {"id": player and player["id"], "name": player and player["name"], "position": position, "points": None if points is None else round(points)}


def _day(value: str) -> date:
    return date.fromisoformat(value[:10])
