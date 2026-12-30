"""What needs the manager's attention now: a handful of topics for the start page, the most urgent first.

Everything comes from what the game shows the manager. What counts as urgent is our own guide value, not the game's. The result
holds codes and numbers; the page words them. Nothing is changed in the game."""

from datetime import date
from typing import Any

from . import condition, game, matches, player, tactics, training, workload
from .bridge import Bridge, BridgeError

# The most urgent first, and within one urgency the topics in this order.
URGENCIES = ["now", "soon", "later"]
TOPICS = ["eleven", "offers", "load", "mood", "contracts", "plan"]
MOST = 5
# Days until a contract ends. In the last half year other clubs can often sign a player for free afterwards.
_LAST_MONTH, _HALF_A_YEAR, _YEAR = 31, 183, 365
# The game counts morale from 1 to 20 with 10 in the middle.
_LOW_MORALE = 8
# Asking why takes a read for each player, so only for as many as the page shows.
_ASK_WHY = 3
_PLAN_DAYS = 7


def today(bridge: Bridge) -> dict[str, Any]:
    """At most MOST topics with those they are about. less_urgent names topics left out, unreadable what the game didn't answer."""
    status, squad, states = game.status(bridge), game.squad(bridge), condition.squad_condition(bridge)
    day = _day(status.get("game_date"))
    eleven = tactics.bench(bridge)["eleven"]
    season = matches.matches(bridge)
    load = workload.check(squad, states, training.managed_training(bridge), season)
    coming = min((one["date"] for one in season["upcoming"] if one["date"]), default=None)
    unreadable = []
    try:
        signed = player.contracts(bridge)["players"]
    except BridgeError:
        signed, unreadable = [], ["contracts"]

    starters = {one["id"] for one in eleven if one["id"]}
    borrowed = {one["id"] for one in squad["players"] if one["on_loan"] and one["contract_club"] != status.get("club")}
    found = [
        _eleven(eleven, {state["id"]: state for state in states["players"]}, coming),
        # What becomes of a borrowed player is up to their own club.
        _offers([one for one in signed if one["id"] not in borrowed]),
        _load(load["players"], starters),
        _mood(bridge, squad["players"], status.get("club")),
        _contracts([one for one in signed if one["id"] not in borrowed], day, starters),
        _plan(load["plan"], day),
    ]
    topics = sorted((one for one in found if one), key=lambda one: (URGENCIES.index(one["urgency"]), TOPICS.index(one["topic"])))
    return {"game_date": status.get("game_date"), "topics": topics[:MOST], "less_urgent": [one["topic"] for one in topics[MOST:]],
            "unreadable": unreadable}


def _eleven(eleven: list[dict[str, Any]], states: dict[Any, dict[str, Any]], coming: str | None) -> dict[str, Any] | None:
    """Places in the eleven whose holder can't play, or that nobody holds."""
    players = []
    for place in eleven:
        state = states.get(place["id"], {})
        if not place["id"]:
            players.append({**place, "reason": "vacant"})
        elif state.get("injury"):
            players.append({**place, "reason": "injured", "expected_absence": state["injury"].get("expected_absence")})
        elif state.get("bans"):
            players.append({**place, "reason": "banned", "scope": state["bans"][0]["scope"]})
        elif reason := game.misses(state, coming):
            # A ban the game gives no competition for has nothing more to say than that.
            players.append({**place, "reason": "ineligible" if reason == "banned" else reason, "until": state.get("away_until")})
    return _topic("eleven", "now", players)


def _offers(signed: list[dict[str, Any]]) -> dict[str, Any] | None:
    return _topic("offers", "now", [{"id": one["id"], "name": one["name"], "offers": one["offers"]} for one in signed if one["offers"]])


def _load(judged: list[dict[str, Any]], starters: set[Any]) -> dict[str, Any] | None:
    """Those the workload check wants to rest or ease, of each the starters first."""
    players = [one | {"starts": one["id"] in starters} for one in judged if one["level"] in ("rest", "ease")]
    players.sort(key=lambda one: (one["level"] != "rest", not one["starts"]))
    return _topic("load", "now" if players and players[0]["level"] == "rest" else "soon", players)


def _mood(bridge: Bridge, people: list[dict[str, Any]], club: str | None) -> dict[str, Any] | None:
    """First-team players in low spirits, with what the game says bothers them."""
    low = [one for one in people if one["first_team_squad"] and not (one["on_loan"] and one["contract_club"] == club)
           and one["morale_value"] and one["morale_value"] <= _LOW_MORALE]
    low.sort(key=lambda one: one["morale_value"])
    players = []
    for index, one in enumerate(low):
        reasons: list[str] = []
        if index < _ASK_WHY:
            try:
                reasons = condition.player_happiness(bridge, one["id"])["negatives"]
            except BridgeError:
                pass  # the low morale stands without it
        players.append({"id": one["id"], "name": one["name"], "morale": one["morale"], "bothered_by": reasons})
    return _topic("mood", "soon", players)


def _contracts(signed: list[dict[str, Any]], day: date | None, starters: set[Any]) -> dict[str, Any] | None:
    players = []
    for one in signed:
        until = _day(one["contract_until"])
        if day and until and 0 <= (days := (until - day).days) <= _YEAR:
            players.append({"id": one["id"], "name": one["name"], "until": one["contract_until"], "days": days, "starts": one["id"] in starters})
    players.sort(key=lambda one: (one["days"], not one["starts"]))
    days = players[0]["days"] if players else 0
    return _topic("contracts", "now" if days <= _LAST_MONTH else "soon" if days <= _HALF_A_YEAR else "later", players)


def _plan(problems: list[dict[str, Any]] | None, day: date | None) -> dict[str, Any] | None:
    """Sessions of the next days that get in the way of recovery around a match."""
    near = [one for one in problems or [] if day and (when := _day(one["date"])) and 0 <= (when - day).days <= _PLAN_DAYS]
    return {"topic": "plan", "urgency": "soon", "players": [], "problems": near} if near else None


def _topic(topic: str, urgency: str, players: list[dict[str, Any]]) -> dict[str, Any] | None:
    return {"topic": topic, "urgency": urgency, "players": players} if players else None


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None
