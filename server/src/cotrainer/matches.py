"""The user's matches this season."""

from typing import Any

from . import values
from .bridge import Bridge, BridgeError

# Sizes the fixture list like the game's own screen: the season so far and the next few matches.
_WINDOW = [("ctx", "PreviousAmount:100"), ("ctx", "FutureAmount:3"), ("ctx", "FixturePadding:0"), ("ctx", "YearIndex:0")]
_LIST = "Team.FixtureList"

_SIDED = {
    "goals": "Score", "xg": "ExpectedGoals", "possession": "Possession", "shots": "Shots", "shots_on_target": "ShotsOnTarget",
}
_FIXTURE = [
    "FixtureDate", "Competition.Name", "Competition.IsFriendly", "HasResult",
    *(f"{side}Team.{name}" for side in ("Home", "Away") for name in ("UniqueId", "Name")),
    *(f"{side}{path}" for side in ("Home", "Away") for path in _SIDED.values()),
]

# What a match's player lines hold beyond the names, which come from a read of their own.
_PLAYER_STATS = {
    "goals": "Goals", "assists": "Assists", "xg": "ExpectedGoals", "xa": "ExpectedAssists", "shots": "TotalShots",
    "shots_on_target": "ShotsOnTarget", "key_passes": "KeyPasses", "clear_cut_chances": "ClearCutChances",
    "passes_attempted": "PassAttempts", "passes_completed": "PassCompleted", "progressive_passes": "ProgressivePasses",
    "dribbles": "DribblesMade", "crosses_attempted": "CrossAttempts", "crosses_completed": "CrossesCompleted",
    "tackles_attempted": "TackleAttempts", "tackles_completed": "TackleCompleted", "interceptions": "Interceptions",
    "possession_won": "PossessionWon", "possession_lost": "PossessionLost", "aerials_attempted": "AerialDuelsAttempted",
    "aerials_won": "AerialDuelsCompleted", "pressures_completed": "PressuresCompleted", "distance_km": "DistanceRan",
    "yellow_card": "YellowCardedInMatch", "red_card": "RedCardedInMatch",
}


def matches(bridge: Bridge, include_friendlies: bool = True) -> dict[str, Any]:
    team, fixtures = _fixtures(bridge)
    chosen = [match for match in fixtures if include_friendlies or not match["friendly"]]
    return {
        "team": team,
        "played": [match for match in chosen if match["played"]],
        "upcoming": [match for match in chosen if not match["played"]],
    }


def match(bridge: Bridge, index: int) -> dict[str, Any]:
    _, fixtures = _fixtures(bridge)
    if not 0 <= index < len(fixtures):
        raise BridgeError(f"There is no match {index}; fm_get_matches lists them.")
    summary = fixtures[index]
    if not summary["played"]:
        raise BridgeError(f"Match {index} hasn't been played yet.")

    ours = summary["venue"] == "home"
    lineup = _lineup(bridge, index)
    return summary | {
        "team_stats": _stats(bridge, index, ours),
        "opponent_stats": _stats(bridge, index, not ours),
        "players": _players(bridge, index, ours, lineup),
        "opponent_players": _players(bridge, index, not ours, {}),
        **_findings(bridge, index),
    }


def review(bridge: Bridge, last: int = 5) -> dict[str, Any]:
    """What the analysts found in the latest matches, the newest first. The game keeps this for about five matches."""
    _, fixtures = _fixtures(bridge)
    played = [one for one in fixtures if one["played"]][-last:]
    return {"matches": [one | _findings(bridge, one["match_index"]) for one in reversed(played)]}


def _findings(bridge: Bridge, index: int) -> dict[str, Any]:
    paths = ["PostMatchAnalysisKeyFindings", "PlayerOfTheMatch.Name", "PlayerOfTheMatchRating"]
    raw = bridge.get("/get", [*_on_match(index), ("base", f"{_LIST}[{index}]"), ("props", ",".join(paths))])["values"]
    points = [values.text(point.get("AnalysisPointString")) for point in raw.get(paths[0]) or []]
    return {"key_findings": [point for point in points if point],
            "player_of_the_match": raw.get(paths[1]), "player_of_the_match_rating": values.rating(raw.get(paths[2]))}


def compare(
    bridge: Bridge, matches_a: list[int] | None = None, matches_b: list[int] | None = None, last: int = 5,
    include_friendlies: bool = False,
) -> dict[str, Any]:
    """Two groups of played matches side by side. Without indexes: the last few against all before them."""
    played = {one["match_index"]: one for one in matches(bridge, True)["played"]}
    if matches_a is None and matches_b is None:
        if last < 1:
            raise BridgeError("last has to be 1 or more.")
        order = [index for index, one in played.items() if include_friendlies or not one["friendly"]]
        if not order:
            raise BridgeError("No competitive match has been played yet. With include_friendlies the friendlies count too.")
        matches_a, matches_b = order[:-last], order[-last:]
    elif matches_a is None or matches_b is None:
        raise BridgeError("Give both groups of matches, or neither.")
    unknown = [index for index in [*matches_a, *matches_b] if index not in played]
    if unknown:
        raise BridgeError(f"No played match with the index {unknown[0]}; fm_get_matches lists them.")
    a, b = (_summary([played[index] for index in dict.fromkeys(group)]) for group in (matches_a, matches_b))
    shared = [field for field, value in a["per_match"].items() if value is not None and b["per_match"].get(field) is not None]
    return {"a": a, "b": b, "change": {field: round(b["per_match"][field] - a["per_match"][field], 2) for field in shared}}


def _summary(group: list[dict[str, Any]]) -> dict[str, Any]:
    margins = [one["goals_for"] - one["goals_against"] for one in group]
    wins, draws = sum(margin > 0 for margin in margins), margins.count(0)
    per_match: dict[str, Any] = {"points": _mean([3 if margin > 0 else int(margin == 0) for margin in margins])}
    for side in ("for", "against"):
        for field in _SIDED:
            per_match[f"{field}_{side}"] = _mean([one[f"{field}_{side}"] for one in group])
        rated = [one for one in group if one[f"xg_{side}"] is not None and one[f"shots_{side}"] is not None]
        shots, xg = (sum(one[f"{field}_{side}"] for one in rated) for field in ("shots", "xg"))
        per_match[f"xg_per_shot_{side}"] = round(xg / shots, 3) if shots else None
        # Above 0: more goals than the chances were worth.
        per_match[f"goals_minus_xg_{side}"] = _mean([one[f"goals_{side}"] - one[f"xg_{side}"] for one in rated])
    return {
        "matches": [{field: one[field] for field in ("match_index", "date", "opponent", "competition")} for one in group],
        "count": len(group), "wins": wins, "draws": draws, "losses": len(group) - wins - draws, "per_match": per_match,
    }


def _mean(numbers: list[Any]) -> float | None:
    known = [number for number in numbers if number is not None]
    return round(sum(known) / len(known), 2) if known else None


def _fixtures(bridge: Bridge) -> tuple[str | None, list[dict[str, Any]]]:
    team = bridge.get("/get", [("root", "Human"), ("props", "Team.UniqueId,Team.Name")])["values"]
    answer = bridge.get("/get", [("root", "Human"), ("list", _LIST), ("contexts", True), *_WINDOW, ("props", ",".join(_FIXTURE))])
    return team.get("Team.Name"), [_fixture(i, item["values"], team.get("Team.UniqueId")) for i, item in enumerate(answer["items"])]


def _fixture(index: int, raw: dict[str, Any], team_id: int | None) -> dict[str, Any]:
    us, them = ("Home", "Away") if raw.get("HomeTeam.UniqueId") == team_id else ("Away", "Home")
    result: dict[str, Any] = {
        "match_index": index,
        "date": raw.get("FixtureDate"),
        "competition": raw.get("Competition.Name"),
        "friendly": raw.get("Competition.IsFriendly"),
        "venue": us.lower(),
        "opponent": raw.get(f"{them}Team.Name"),
        "played": raw.get("HasResult") is True,
    }
    # An unplayed match answers with filler (-1 goals, 50% possession), so its numbers are left out.
    if result["played"]:
        for field, path in _SIDED.items():
            result[f"{field}_for"] = number(raw.get(us + path))
            result[f"{field}_against"] = number(raw.get(them + path))
    return result


def _on_match(index: int, home: bool | None = None) -> list[tuple[str, Any]]:
    side = [] if home is None else [("ctx", f"isHomeTeam:{str(home).lower()}")]
    return [("root", "Human"), ("contexts", True), *_WINDOW, *side]


def _stats(bridge: Bridge, index: int, home: bool) -> dict[str, Any]:
    answer = bridge.get("/get", [*_on_match(index, home), ("base", f"{_LIST}[{index}]"), ("props", "Stats")])
    stats = {name: number(value) for name, value in (answer["values"].get("Stats") or {}).items()}
    stats.pop("AverageRating", None)  # the same as AverageRatingFloat, times 100
    return stats


def _lineup(bridge: Bridge, index: int) -> dict[int, dict[str, Any]]:
    """The user's players by database index, with where and as what they played in each phase."""
    lineup: dict[int, dict[str, Any]] = {}
    for in_possession, phase in ((True, "in_possession"), (False, "out_of_possession")):
        query = [*_on_match(index), ("ctx", f"InPossession:{str(in_possession).lower()}"), ("base", f"{_LIST}[{index}]")]
        answer = bridge.get("/get", [*query, ("props", "PastMatchPlayerTacticData")])
        for place in answer["values"].get("PastMatchPlayerTacticData") or []:
            player = lineup.setdefault(place["PlayerIndex"], {})
            player[f"position_{phase}"] = values.position(place.get("Position"))
            player[f"role_{phase}"] = values.role(bridge, place.get("PositionRole"), in_possession)
    return lineup


def _players(bridge: Bridge, index: int, home: bool, lineup: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    query = _on_match(index, home)
    lines = bridge.get("/get", [*query, ("base", f"{_LIST}[{index}]"), ("props", "PlayerMatchStats")])
    people = bridge.get("/get", [*query, ("list", f"{_LIST}[{index}].PlayerMatchStats"), ("props", "Player,Player.UniqueId,Player.Name")])
    named = {(item["values"].get("Player") or {}).get("index"): item["values"] for item in people["items"]}

    players = []
    for line in lines["values"].get("PlayerMatchStats") or []:
        # The bench is listed too; who never came on has covered no distance.
        if not line.get("DistanceRan"):
            continue
        place = line["player"]["index"]
        person = named.get(place, {})
        players.append({
            "id": person.get("Player.UniqueId"),
            "name": person.get("Player.Name"),
            "rating": values.rating(line.get("TotalRating")),
            # The game keeps positions and roles for the user's starters only.
            **({"started": place in lineup, **lineup.get(place, {})} if lineup else {}),
            **{field: number(line.get(path)) for field, path in _PLAYER_STATS.items()},
        })
    return players


def number(value: Any) -> Any:
    """Goals come as text and decimals with float noise."""
    if isinstance(value, float):
        return round(value, 2)
    return int(value) if isinstance(value, str) and value.lstrip("-").isdigit() else value
