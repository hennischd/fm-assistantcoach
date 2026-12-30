"""The user's match while it is being played. The game keeps this record only from kick-off until the match is left."""

from typing import Any

from . import course, matches, suggestions, values
from .bridge import Bridge, BridgeError
from .tactics import SLOT_PLAYER

_MATCH = [("root", "Match"), ("contexts", True)]
_HEAD = [
    "FixtureDate", "Competition.Name", "HomeTeam.UniqueId", "HomeTeam.Name", "AwayTeam.UniqueId", "AwayTeam.Name", "MatchTime",
    "MatchStatePeriod", "MatchHomeScore", "MatchAwayScore",
]
_EVENTS = {1: "goal", 2: "own_goal", 3: "penalty", 7: "shootout_scored", 8: "shootout_missed", 38: "booking"}
_TEAM = {
    "shots": "TotalShots", "shots_on_target": "ShotsOnTarget", "long_shots": "LongShots", "xg": "ExpectedGoals",
    "possession": "TotalPossession", "passes": "PassAttempts", "pass_completion": "PassCompletionPercentage",
    "final_third_passes": "FinalThirdPasses", "progressive_passes": "ProgressivePasses", "corners": "Corners",
    "crosses": "CrossAttempts", "crosses_completed": "CrossesCompleted", "tackles_won_percent": "TackleCompletionPercentage",
    "headers_won_percent": "HeaderCompletionPercentage", "passes_allowed_per_defensive_action": "OppositionPassesPerDefensiveAction",
    "fouls": "FoulsMade", "yellow_cards": "YellowCards", "red_cards": "RedCards", "rating": "AverageRatingFloat",
    "lightly_injured": "MatchTeamLightInjuredPlayersCount",
}
_PLAYER = {
    "goals": "Goals", "assists": "Assists", "xg": "ExpectedGoals", "xa": "ExpectedAssists", "shots": "TotalShots",
    "shots_on_target": "ShotsOnTarget", "key_passes": "KeyPasses", "clear_cut_chances": "ClearCutChances",
    "passes_attempted": "PassAttempts", "pass_completion": "PassCompletionPercentage", "progressive_passes": "ProgressivePasses",
    "dribbles": "DribblesMade", "crosses_attempted": "CrossAttempts", "crosses_completed": "CrossesCompleted",
    "tackles_attempted": "TackleAttempts", "tackles_completed": "TackleCompleted", "interceptions": "Interceptions",
    "possession_won": "PossessionWon", "possession_lost": "PossessionLost", "aerials_attempted": "AerialDuelsAttempted",
    "aerials_won": "AerialDuelsCompleted", "saves": "TotalSaves", "distance_km": "DistanceRan",
    "yellow_card": "YellowCardedInMatch", "red_card": "RedCardedInMatch",
}
_CONDITION = ["UniqueId", "player.Player.Name", "player.IsSub", "player.Condition", "player.CameOnMinute", "player.CameOffMinute"]


def current(bridge: Bridge) -> dict[str, Any]:
    """The score, both teams' numbers, the user's players with condition and rating, what the bench advises and what our own
    rules of thumb suggest."""
    head = _head(bridge)
    if head is None:
        return {"running": False}
    user = bridge.get("/get", [("root", "Human"), ("props", "Team.UniqueId,Name,Club.Name")])["values"]
    own = user.get("Team.UniqueId")
    sides = {head.get("HomeTeam.UniqueId"): "home", head.get("AwayTeam.UniqueId"): "away"}
    if own not in sides:
        raise BridgeError("The match that is open isn't one of the user's team.")
    home = sides[own] == "home"
    us, them = ("Home", "Away") if home else ("Away", "Home")
    first, seats = ([with_ball | without_ball for with_ball, without_ball in zip(
        _phase(bridge, span, True), _phase(bridge, span, False), strict=True) if with_ball["id"]] for span in ("0:10", "11:20"))
    formations = {key: _formation(bridge, in_possession) for in_possession, key in ((True, "in_possession"), (False, "out_of_possession"))}
    fitness = {raw.get("UniqueId"): raw for raw in _rows(bridge, [("list", "MatchPlayers"), ("props", ",".join(_CONDITION))])}
    numbers = _players(bridge, home)
    # Everybody keeps their slot when players are changed, so the minutes tell who is on the pitch. A twelfth substitute's slot
    # can't be read: they show up in the statistics once they have come on, without a position.
    starters = {place["id"] for place in first}
    people = {place["id"]: place for place in [*first, *seats]}
    people |= {number: {"id": number, "name": _name(fitness.get(number))} for number in numbers if number not in people}
    people = {number: place | _fitness(fitness.get(number)) for number, place in people.items()}
    off = {number for number, person in people.items() if person["came_off"]}
    on_pitch = {number for number, person in people.items() if number not in off and (number in starters or person["came_on"])}
    now = {
        "running": True, "date": head.get("FixtureDate"), "competition": head.get("Competition.Name"), "venue": "home" if home else "away",
        "team": head.get(f"{us}Team.Name"), "opponent": head.get(f"{them}Team.Name"),
        "time": head.get("MatchTime"), "period": head.get("MatchStatePeriod"),
        "goals_for": head.get(f"Match{us}Score"), "goals_against": head.get(f"Match{them}Score"),
        "team_stats": _stats(bridge, home), "opponent_stats": _stats(bridge, not home),
        "formations": formations,
        "events": _events(bridge, {_name(fitness.get(number)) for number in people}),
        "advice": _advice(bridge),
        "summary": _summary(bridge) if _first_half_over(head) else None,
        "players": [person | numbers.get(number, {}) for number, person in people.items() if number in on_pitch],
        "bench": [{"id": number, "name": _name(fitness.get(number))} | _fitness(fitness.get(number))
                  for number in people if number not in on_pitch and number not in off],
        "taken_off": [{"id": number, "name": _name(fitness.get(number))} | _fitness(fitness.get(number)) | numbers.get(number, {}) for number in people if number in off],
        "opponent_players": [{"id": number, "name": _name(raw)} | _fitness(raw) for number, raw in fitness.items() if number not in people],
    }
    now |= {"suggestions": suggestions.read(bridge, now)}
    # The game forgets the advice and the course of a match once it is left, so what was read is kept for the analysis.
    course.keep({"manager": user.get("Name"), "club": user.get("Club.Name")}, now)
    return now


def _head(bridge: Bridge) -> dict[str, Any] | None:
    """None while no match of the user is open: the game then doesn't even know the record."""
    try:
        raw = bridge.get("/get", [*_MATCH, ("props", ",".join(_HEAD))])["values"]
    except BridgeError as error:
        if "No root binding named 'Match'" in str(error):
            return None
        raise
    return raw if raw.get("MatchTime") else None


def _rows(bridge: Bridge, query: list[tuple[str, Any]]) -> list[dict[str, Any]]:
    return [row["values"] for row in bridge.get("/get", [*_MATCH, *query])["items"]]


def _side(home: bool) -> tuple[str, str]:
    return "ctx", f"isHomeTeam:{str(home).lower()}"


def _stats(bridge: Bridge, home: bool) -> dict[str, Any]:
    raw = bridge.get("/get", [*_MATCH, _side(home), ("props", "Stats")])["values"].get("Stats") or {}
    return team_numbers(raw)


def team_numbers(raw: dict[str, Any]) -> dict[str, Any]:
    """The game's statistics of a team, during a match or after it, by our names."""
    return {field: matches.number(raw.get(path)) for field, path in _TEAM.items()}


def _players(bridge: Bridge, home: bool) -> dict[int, dict[str, Any]]:
    paths = ["Player.UniqueId", "TotalRating", *_PLAYER.values()]
    rows = _rows(bridge, [("list", "PlayerMatchStats"), _side(home), ("props", ",".join(paths))])
    return {raw["Player.UniqueId"]: {"rating": values.rating(raw.get("TotalRating"))}
            | {field: matches.number(raw.get(path)) for field, path in _PLAYER.items()} for raw in rows if raw.get("Player.UniqueId")}


def _tactic(in_possession: bool) -> list[tuple[str, Any]]:
    return [*_MATCH, ("base", "Tactic"), ("ctx", f"InPossession:{str(in_possession).lower()}")]


def _formation(bridge: Bridge, in_possession: bool) -> str | None:
    return bridge.get("/get", [*_tactic(in_possession), ("props", "FormationName")])["values"].get("FormationName")


def _places(bridge: Bridge, span: str, in_possession: bool) -> list[dict[str, Any]]:
    paths = [f"{SLOT_PLAYER}.UniqueId", f"{SLOT_PLAYER}.Name", "PositionValue", "PositionRole"]
    answer = bridge.get("/get", [*_tactic(in_possession), ("each", f"TeamSelectionIndex:{span}"), ("props", ",".join(paths))])
    return [{"id": raw.get(paths[0]), "name": raw.get(paths[1]), "position": raw.get(paths[2]), "role": raw.get(paths[3])}
            for raw in (row["values"] for row in answer["items"])]


def _phase(bridge: Bridge, span: str, in_possession: bool) -> list[dict[str, Any]]:
    phase = "in_possession" if in_possession else "out_of_possession"
    return [{"id": place["id"], "name": place["name"], f"position_{phase}": values.position(place["position"]),
             f"role_{phase}": values.role(bridge, place["role"], in_possession)} for place in _places(bridge, span, in_possession)]


def _name(raw: dict[str, Any] | None) -> str | None:
    return (raw or {}).get("player.Player.Name")


def _fitness(raw: dict[str, Any] | None) -> dict[str, Any]:
    raw = raw or {}
    return {"condition": raw.get("player.Condition"), "came_on": raw.get("player.CameOnMinute") or None, "came_off": raw.get("player.CameOffMinute") or None}


def _events(bridge: Bridge, own: set[str | None]) -> list[dict[str, Any]]:
    paths = ["IncidentType", "TimeString", "Player.Name", "Player2.Name"]
    rows = _rows(bridge, [("list", "Incidents"), ("ctx", "ShowAllEventTypes:true"), ("props", ",".join(paths))])
    return [{"minute": raw.get("TimeString"), "event": _EVENTS[raw["IncidentType"]], "player": raw.get("Player.Name"),
             "assist": raw.get("Player2.Name") if raw["IncidentType"] == 1 else None, "own_player": raw.get("Player.Name") in own}
            for raw in rows if raw.get("IncidentType") in _EVENTS]


def _advice(bridge: Bridge) -> list[dict[str, Any]]:
    """What the staff suggests. Results from other grounds come in the same list, but without a suggestion."""
    raw = bridge.get("/get", [*_MATCH, ("props", "MatchDugoutTimelineEvents")])["values"].get("MatchDugoutTimelineEvents") or []
    return [{"minute": one.get("AnalysisFeedbackMinute"), "text": values.text(one.get("Text")), "suggestion": values.text(one["Description"])}
            for one in raw if one.get("Description")]


def _first_half_over(head: dict[str, Any]) -> bool:
    """From kick-off on the game sums up a first half that has hardly begun ("was rather even")."""
    minute = str(head.get("MatchTime")).partition(":")[0]
    return head.get("MatchStatePeriod") == "HalfTime" or not minute.isdecimal() or int(minute) >= 45


def _summary(bridge: Bridge) -> str | None:
    raw = bridge.get("/get", [*_MATCH, ("props", "MatchMomentum")])["values"].get("MatchMomentum") or {}
    return values.text(raw.get("PerformanceSummary"))
