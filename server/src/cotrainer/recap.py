"""The season so far, or as a whole once it is over: table, results, best players and who improved, for a picture to share.

Everything comes from what the game shows the manager and from the attributes history.py kept on earlier game days. What the game
doesn't answer, or what is still too little to say something, is named as such. The manager's name stays out: the picture is made
to be shown to others. The result holds codes and numbers; the page words and draws them. Nothing is changed in the game."""

from collections.abc import Callable
from typing import Any

from . import game, history, league, matches, player, talents
from .bridge import Bridge, BridgeError

BEST = ["goals", "assists", "average_rating"]
PARTS = ["table", "matches_of_the_league", "players", "ranks"]
_MOST = 3
_IMPROVED = 6
# A rating counts from this share of the possible minutes on. A player with one good evening isn't the best of a season.
_MINUTES = 1 / 3
# Places in the league's rankings worth telling.
_TOP = 10


def recap(bridge: Bridge) -> dict[str, Any]:
    history.record(bridge)
    status, squad = game.status(bridge), game.squad(bridge)["players"]
    fixtures = matches.matches(bridge, include_friendlies=False)
    unreadable: list[str] = []

    def part(name: str, read: Callable[[], Any]) -> Any:
        try:
            return read()
        except BridgeError:
            unreadable.append(name)
            return None

    table = part("table", lambda: league.table(bridge)["table"])
    division = part("matches_of_the_league", lambda: league.league_name(bridge))
    season = part("players", lambda: player.season(bridge)["players"])
    ranks = part("ranks", lambda: league.leaders(bridge, _TOP, BEST)["rankings"])

    today, played = str(status.get("game_date"))[:10], fixtures["played"]
    own = next((row for row in table or [] if row["team"] == fixtures["team"]), None)
    # What somebody on loan elsewhere did there isn't the club's season.
    away = {one["id"] for one in squad if one["on_loan"] and one["contract_club"] == status.get("club")}
    return {
        "club": status.get("club"), "game_date": status.get("game_date"), "season": _season(today), "league": division,
        "finished": _finished(table, fixtures["upcoming"]),
        "table": table,
        # Before the first matchday the order means nothing.
        "place": own["position"] if own and any(row["played"] for row in table or []) else None,
        "points": own["points"] if own else None, "team": fixtures["team"],
        "record": _record(played), "competitions": _competitions(played, division), "biggest_win": _biggest_win(played),
        "course": _course([one for one in played if one["competition"] == division]) if division else None,
        "best": season and _best([one for one in season if one["id"] not in away], len(played), ranks),
        "development": _development(squad, history.season_changes(bridge)),
        "unreadable": unreadable,
        "guide": {"minutes": round(_MINUTES * 100), "enough_days": talents.ENOUGH_DAYS, "top": _TOP}}


def _season(today: str) -> list[int] | None:
    """The years it begins and ends in. Like everywhere here, a season begins on 1 July."""
    if not today[:4].isdecimal():
        return None
    year = int(today[:4]) - (today[5:7] < "07")
    return [year, year + 1]


def _finished(table: list[dict[str, Any]] | None, upcoming: list[dict[str, Any]]) -> bool:
    """Everybody met everybody twice and nothing is left to play. If in doubt it isn't over."""
    return bool(table) and not upcoming and all((row["played"] or 0) >= 2 * (len(table) - 1) for row in table)


def _record(played: list[dict[str, Any]]) -> dict[str, Any]:
    margins = [_margin(one) for one in played]
    return {
        "played": len(played), "won": sum(margin > 0 for margin in margins), "drawn": margins.count(0), "lost": sum(margin < 0 for margin in margins),
        **{f"goals_{side}": sum(one[f"goals_{side}"] for one in played) for side in ("for", "against")},
        **{f"xg_{side}": matches.mean([one[f"xg_{side}"] for one in played]) for side in ("for", "against")}}


def _competitions(played: list[dict[str, Any]], division: str | None) -> list[dict[str, Any]]:
    """The other competitions beside the league, in the order they began."""
    names = dict.fromkeys(one["competition"] for one in played if one["competition"] != division)
    return [{"competition": name, **_record([one for one in played if one["competition"] == name])} for name in names if name and division]


def _biggest_win(played: list[dict[str, Any]]) -> dict[str, Any] | None:
    won = [one for one in played if _margin(one) > 0]
    best = max(won, key=lambda one: (_margin(one), one["goals_for"]), default=None)
    return best and _short(best)


def _course(played: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The league matches with the points they had brought by then."""
    points, course = 0, []
    for one in sorted(played, key=lambda one: one["date"] or ""):
        margin = _margin(one)
        points += 3 if margin > 0 else int(margin == 0)
        course.append(_short(one) | {"result": "won" if margin > 0 else "drawn" if margin == 0 else "lost", "points": points})
    return course


def _best(season: list[dict[str, Any]], played: int, ranks: dict[str, Any] | None) -> dict[str, Any]:
    """The best _MOST by each number; None if the game left it open for everybody."""
    enough = played * 90 * _MINUTES
    result: dict[str, Any] = {}
    for stat in BEST:
        places = {one["id"]: one["rank"] for one in ranks[stat]["own"] if one["rank"] and one["rank"] <= _TOP} if ranks else {}
        # Without a match nobody has a rating: that is an answer. Goals and assists the game counts from 0.
        if season and stat != "average_rating" and all(one[stat] is None for one in season):
            result[stat] = None
            continue
        having = [one for one in season if one[stat] and (stat != "average_rating" or (one["minutes"] or 0) >= enough)]
        # Of two with as many goals, whoever needed less time is first. Of two ratings the one held for longer counts more.
        having.sort(key=lambda one: (-one[stat], (one["minutes"] or 0) * (-1 if stat == "average_rating" else 1), one["name"] or ""))
        result[stat] = [{"id": one["id"], "name": one["name"], "value": one[stat], "minutes": one["minutes"],
                         "appearances": one["appearances"], "league_rank": places.get(one["id"])} for one in having[:_MOST]]
    return result


def _development(squad: list[dict[str, Any]], changes: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """Attribute points won since the season began, only for those with enough days kept."""
    kept = [one | found for one in squad if (found := (changes.get(one["id"]) or {}).get("this_season"))]
    days = {one["id"]: history.days(one) for one in kept}
    judged = [one for one in kept if days[one["id"]] >= talents.ENOUGH_DAYS]
    improved = sorted((one for one in judged if one["change"] > 0), key=lambda one: (-one["change"], one["age"] or 99, one["name"] or ""))
    return {
        "improved": [{field: one[field] for field in ("id", "name", "age", "change", "since")} for one in improved[:_IMPROVED]],
        "better": len(improved), "worse": sum(one["change"] < 0 for one in judged), "judged": len(judged),
        "days": max(days.values(), default=0)}


def _margin(one: dict[str, Any]) -> int:
    return one["goals_for"] - one["goals_against"]


def _short(one: dict[str, Any]) -> dict[str, Any]:
    return {field: one[field] for field in ("date", "competition", "opponent", "venue", "goals_for", "goals_against")}
