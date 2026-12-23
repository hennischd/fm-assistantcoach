"""A training plan for the next four weeks, built around the real matches, the user's tactic and what the team has learned least.

It is only shown: nothing is written to the game, the user enters it there. Which attributes stand for which session and
the rhythm of a week are adapted from Kaderkompass (github.com/grimmok/Kaderkompass, MIT, see NOTICE.md). They are guide
values, not the game's. The result holds codes and numbers; whoever shows it words them."""

from datetime import date, timedelta
from typing import Any

from . import game, league, matches, profile, tactics
from .bridge import Bridge

WEEKS = 4
# Only these eight sessions make the team more familiar with the tactic. For each the phase, the positions it is about
# (None: everyone but the keeper) and the game's numbers for the attributes it leans on.
_BACK = {"DC", "DL", "DR", "WBL", "WBR", "DM", "SW"}
_WIDE = {"DL", "DR", "WBL", "WBR", "ML", "MR", "AML", "AMR"}
AREAS: dict[str, tuple[str, set[str] | None, list[int]]] = {
    "in_possession_shape": ("in_possession", None, [33, 35, 29, 26]),
    "passing_style": ("in_possession", _BACK | {"MC"}, [18, 28, 22, 23]),
    "build_up": ("in_possession", _BACK | {"GK"}, [18, 23, 37, 29]),
    "chance_creation": ("in_possession", {"MC", "ML", "MR", "AMC", "AML", "AMR", "ST"}, [28, 18, 12, 31]),
    "out_of_possession_shape": ("out_of_possession", None, [34, 35, 38, 29]),
    "line_of_engagement": ("out_of_possession", _BACK, [42, 39, 26, 34]),
    "pressing_intensity": ("out_of_possession", None, [36, 43, 25, 39]),
    "pressing_trap": ("out_of_possession", _WIDE | {"DM", "MC"}, [26, 21, 36, 39]),
}
PRESSING = {"line_of_engagement", "pressing_intensity", "pressing_trap"}
# What a style of play needs most, for places no weakness claims.
_IN_POSSESSION = {
    "possession": ["passing_style", "build_up", "in_possession_shape", "chance_creation"],
    "direct": ["chance_creation", "passing_style", "in_possession_shape", "build_up"],
    "balanced": ["in_possession_shape", "chance_creation", "passing_style", "build_up"],
}
_OUT_OF_POSSESSION = {
    True: ["line_of_engagement", "pressing_intensity", "out_of_possession_shape", "pressing_trap"],
    False: ["out_of_possession_shape", "line_of_engagement", "pressing_intensity", "pressing_trap"],
}
_DEVELOPMENT = {"possession_ball_work": [18, 23, 28], "attacking_ball_work": [13, 33, 31], "defensive_ball_work": [21, 17, 34]}
_STAMINA = [43, 46]
# This far below the average of all areas an area counts as weak: in attribute points, or in per cent of the game's rating.
_BELOW = {"average": 0.3, "learned": 3}
# The game rates how well the team knows each area under these names, where they differ from ours.
_RATED_AS = {"build_up": "build_up_strategy"}
_UNFIT = 11.5
# How often a session gets a place: the weakest area, other weak ones, the rest.
_WEIGHTS = (3, 2, 1)


def training_plan(bridge: Bridge) -> dict[str, Any]:
    today = date.fromisoformat(game.status(bridge)["game_date"][:10])
    tactic = tactics.managed_tactic(bridge)
    starters = starters_of(tactic["lineup"], profile.squad_attributes(bridge))
    instructions = tactic["team_instructions"]
    pressing = presses(instructions)
    style = _style(instructions)

    areas = rated(starters)
    known = learned(bridge)
    for area in areas:
        area["learned"] = known.get(area["session"])
    # What the team has learned is what these sessions change, so it counts before the attributes behind them.
    basis = "learned" if known else "average"
    for area in weigh(areas, basis):
        # Who doesn't press high gains little from training it, unless the game itself sees it lacking.
        area["left_out"] = area["weak"] and not known and not pressing and area["session"] in PRESSING
    urgent = [area["session"] for area in areas if area["weak"] and not area["left_out"]]

    outfield = [starter for starter in starters if starter["position_in_possession"] != "GK"]
    # The lowest comes first, as in areas; without any numbers the order above holds.
    development = sorted(_DEVELOPMENT, key=lambda name: mean(outfield, _DEVELOPMENT[name]) or 0)
    stamina = mean(outfield, _STAMINA)
    fixtures = _fixtures(bridge)
    weeks = _weeks(today, fixtures, _order(urgent, style, pressing), urgent, development, stamina is not None and stamina < _UNFIT)
    return {
        "style": style,
        "pressing": pressing,
        "basis": basis,
        "weeks": weeks,
        "areas": areas,
        "development": development,
        "stamina": _round(stamina),
        "low_stamina": stamina is not None and stamina < _UNFIT,
    }


def presses(instructions: dict[str, str | None]) -> bool:
    return any("Higher" in (instructions.get(name) or "") for name in ("line_of_engagement", "pressing"))


def weigh(areas: list[dict[str, Any]], basis: str) -> list[dict[str, Any]]:
    """Sorts the areas, the lowest first, and marks those clearly below the average of all."""
    areas.sort(key=lambda area: (area[basis] is None, area[basis]))
    known = [area[basis] for area in areas if area[basis] is not None]
    limit = sum(known) / len(known) - _BELOW[basis] if known else 0
    for area in areas:
        area["weak"] = area[basis] is not None and area[basis] <= limit
    return areas


def learned(bridge: Bridge) -> dict[str, int]:
    """How well the team knows each area by the game's rating in per cent. Empty if it rates another tactic than the one in
    use or leaves areas open."""
    rating = tactics.effectiveness(bridge)
    found = rating["tactical_understanding"] if rating["in_use"] and isinstance(rating["tactical_understanding"], dict) else {}
    known = {session: (found.get(_RATED_AS.get(session, session)) or {}).get("overall_effectiveness") for session in AREAS}
    return known if all(isinstance(value, int) for value in known.values()) else {}


def _style(instructions: dict[str, str | None]) -> str:
    passing, transition = instructions.get("passing") or "", instructions.get("attacking_transition") or ""
    return "possession" if "Shorter" in passing else "direct" if "Direct" in passing or "Counter" in transition else "balanced"


def starters_of(lineup: list[dict[str, Any]], attributes: dict[Any, dict[str, Any]]) -> list[dict[str, Any]]:
    starters = []
    for slot in lineup:
        if player := attributes.get(slot["id"]):
            # A range where the scouts aren't sure is no number to go by.
            numbers = {number: value for number, value in player["values"].items() if isinstance(value, int)}
            places = {field: (slot[field] or "").split(" ")[0] for field in ("position_in_possession", "position_out_of_possession")}
            starters.append({"id": slot["id"], "name": player["name"], "names": player["names"], "values": numbers, **places})
    return starters


def rated(starters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every area with the average of those who play it and the two who hold it back most."""
    areas = []
    for session, (phase, positions, numbers) in AREAS.items():
        rated = []
        for starter in starters:
            place = starter[f"position_{phase}"]
            if (place != "GK" if positions is None else place in positions) and (average := mean([starter], numbers)) is not None:
                lowest = min((number for number in numbers if number in starter["values"]), key=starter["values"].__getitem__)
                rated.append((average, {
                    "id": starter["id"], "name": starter["name"], "attribute_id": lowest, "attribute": starter["names"].get(lowest),
                    "value": starter["values"][lowest]}))
        rated.sort(key=lambda item: item[0])
        areas.append({
            "session": session,
            "average": _round(sum(average for average, _ in rated) / len(rated)) if rated else None,
            "held_back_by": [player for _, player in rated[:2]],
        })
    return areas


def mean(starters: list[dict[str, Any]], numbers: list[int]) -> float | None:
    found = [starter["values"][number] for starter in starters for number in numbers if number in starter["values"]]
    return sum(found) / len(found) if found else None


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def _order(urgent: list[str], style: str, pressing: bool) -> list[str]:
    """The weak areas, then the style's own, taking turns with and without the ball."""
    turns = [session for pair in zip(_IN_POSSESSION[style], _OUT_OF_POSSESSION[pressing], strict=True) for session in pair]
    return list(dict.fromkeys([*urgent, *turns]))


def _fixtures(bridge: Bridge) -> dict[date, dict[str, Any]]:
    season = matches.matches(bridge)
    team, fixtures = season["team"], {}
    # The two lists reach differently far ahead; the season's knows home from away and what has been played.
    for match in league.upcoming(bridge)["next_matches"]:
        if match["date"]:
            home = match["home"] == team
            fixtures[_day(match["date"])] = {
                "opponent": match["away" if home else "home"], "venue": "home" if home else "away", "competition": match["competition"]}
    for match in [*season["played"], *season["upcoming"]]:
        if match["date"]:
            fixtures[_day(match["date"])] = {field: match[field] for field in ("opponent", "venue", "competition")}
    return fixtures


def _day(value: str) -> date:
    return date.fromisoformat(value[:10])


def _weeks(
    today: date, fixtures: dict[date, dict[str, Any]], order: list[str], urgent: list[str], development: list[str], unfit: bool,
) -> list[dict[str, Any]]:
    # The running week is planned already, so it begins on the next Monday unless today is one.
    first = today + timedelta(days=-today.weekday() % 7)
    fixtures = dict(fixtures)
    last_known = max(fixtures, default=today)
    assumed = [start for week in range(WEEKS) if (start := first + timedelta(weeks=week)) > last_known]
    for start in assumed:
        fixtures[start + timedelta(days=5)] = {"opponent": None, "venue": None, "competition": None}

    turns = _Turns(order, urgent)
    weeks: list[dict[str, Any]] = []
    for week in range(WEEKS):
        start = first + timedelta(weeks=week)
        # Every other week starts anew, so weeks with the same rhythm repeat and are quicker to enter in the game.
        if week % 2 == 0:
            turns.restart()
        second = development[1 + week % 2]
        days = _days(start, fixtures, turns, [development[0], second], unfit, "out_of_possession" if not urgent else AREAS[urgent[0]][0])
        sessions = [day["sessions"] for day in days]
        same = next((earlier["number"] for earlier in weeks if [day["sessions"] for day in earlier["days"]] == sessions), None)
        weeks.append({"number": week + 1, "starts": start.isoformat(), "match_assumed": start in assumed, "same_as": same, "days": days})
    return weeks


def _days(
    start: date, fixtures: dict[date, dict[str, Any]], turns: "_Turns", development: list[str], unfit: bool, weakest_phase: str,
) -> list[dict[str, Any]]:
    dates = [start + timedelta(days=number) for number in range(7)]
    free_week = not any(day in fixtures for day in dates)
    # The game takes each kind of match preparation once a week.
    preparation = ["defensive_positioning", "ball_progression"]
    if weakest_phase == "in_possession":
        preparation.reverse()
    preparation += ["defensive_block", "final_third"]
    set_pieces = ["corners", "free_kicks", "penalties"]
    bonding, full = True, 0
    days = []
    for day in dates:
        since, until = _distance(day, fixtures, -1), _distance(day, fixtures, 1)
        if day in fixtures:
            # The game fills a match day itself.
            days.append({"date": day.isoformat(), "match": fixtures[day], "sessions": []})
            continue
        if since == 1:
            third = preparation.pop(0) if until == 1 else "team_bonding" if bonding else "rest"
            bonding = bonding and third != "team_bonding"
            sessions = ["recovery", "rest", third]
        elif until == 1:
            sessions = [preparation.pop(0), *turns.take(1), set_pieces.pop(0)]
        elif since == 2:
            sessions = ["recovery", "individual_development", "rest"]
        elif free_week and day.weekday() == 6:
            sessions = ["rest"] * 3
        else:
            hard = (free_week or unfit) and (until is None or until > 2)
            lead = ["conditioning" if hard else "light_conditioning", *development, "individual_development"][full % 4]
            full += 1
            sessions = [lead, *turns.take(2)]
        days.append({"date": day.isoformat(), "match": None, "sessions": sessions})
    return days


def _distance(day: date, fixtures: dict[date, dict[str, Any]], way: int) -> int | None:
    """Days since the last (way -1) or until the next match (way 1), None if there is none."""
    return min((gap for match in fixtures if (gap := (match - day).days * way) > 0), default=None)


class _Turns:
    """Hands out the tactical sessions by weight, spread evenly instead of in blocks."""

    def __init__(self, order: list[str], urgent: list[str]):
        weakest, weak, other = _WEIGHTS
        self.weights = {session: weakest if session in urgent[:1] else weak if session in urgent else other for session in order}
        self.restart()

    def restart(self) -> None:
        self.waiting = dict.fromkeys(self.weights, 0)

    def take(self, count: int) -> list[str]:
        """Different sessions for one day."""
        taken: list[str] = []
        for _ in range(count):
            for session, weight in self.weights.items():
                self.waiting[session] += weight
            chosen = max((session for session in self.waiting if session not in taken), key=self.waiting.__getitem__)
            self.waiting[chosen] -= sum(self.weights.values())
            taken.append(chosen)
        return taken
