"""Who should play and where the squad is thin. Rules of thumb on what the game shows the manager, no AI."""

from typing import Any

from . import condition, game, lineup, tactics, workload
from .bridge import Bridge

# A change has to promise at least this much, in stars, or it's noise.
WORTH_A_CHANGE = 0.5
# Close enough to be an alternative worth knowing.
ON_PAR = 0.25
# How far behind the best a player may be and still count as cover for a position.
GOOD_ENOUGH = 0.5

Places, Players = list[dict[str, Any]], dict[int, dict[str, Any]]


def planning(bridge: Bridge) -> dict[str, Any]:
    """Both answers at once: reading the stars takes the game a while."""
    places, players = read(bridge)
    return {"places": _suggestions(places, players), "positions": depth(places, players)}


def _suggestions(places: Places, players: Players) -> list[dict[str, Any]]:
    """For each place in the eleven: who holds it, whether they can play, and who from outside the eleven would do better."""
    starters = {place["player_id"] for place in places}
    result = []
    for place in places:
        current = _option(players.get(place["player_id"]), place)
        available = current is not None and players[place["player_id"]]["available"]
        bar = current["score"] + WORTH_A_CHANGE if available and current["score"] is not None else None
        options = [
            _option(player, place) for player_id, player in players.items()
            if player_id not in starters and player["available"]]
        better = [option for option in options if option["score"] is not None and (bar is None or option["score"] >= bar)]
        # Without a value for the holder nobody can be called better than them.
        if available and bar is None:
            better = []
        on_par = [
            option for option in options
            if option not in better and not players[option["id"]]["much_played"] and available and current["score"] is not None and option["score"] is not None
            and option["score"] >= current["score"] - ON_PAR]
        result.append({
            "position": place["position"],
            "current": current,
            "current_available": available,
            "better": sorted(better, key=lambda option: -option["score"])[:3],
            "on_par": sorted(on_par, key=lambda option: -option["score"])[:3],
        })
    return result


def depth(places: Places, players: Players) -> list[dict[str, Any]]:
    """For each position of the tactic: how many players are good enough for it, against two for each place. The injured count:
    they come back. Players on trial don't: they have no contract."""
    positions = grouped(places)
    covered = {position: _good_enough(group, players) for position, group in positions.items()}
    planned = _share_out({position: 2 * len(group) for position, group in positions.items()}, covered)
    result = []
    for position, group in positions.items():
        counted = [option for option in covered[position] if planned.get(option["id"]) == position]
        result.append({
            "position": position or None, "places": len(group), "wanted": 2 * len(group), "players": counted,
            "elsewhere": [option for option in covered[position] if option not in counted],
            "staying": sum(not option["borrowed"] for option in counted)})
    return result


def grouped(places: Places) -> dict[str, Places]:
    """The places by position, left and right of the centre together."""
    positions: dict[str, Places] = {}
    for place in places:
        positions.setdefault((place["position"] or "").split(" ")[0], []).append(place)
    return positions


def _good_enough(group: Places, players: Players) -> list[dict[str, Any]]:
    options = []
    for player in players.values():
        if player["loaned_out"] or player.get("trialist"):
            continue
        rated = [option for place in group if (option := _option(player, place))["stars"] is not None]
        if rated:
            options.append(max(rated, key=lambda option: option["stars"]) | {
                "injured": player["injured"], "expected_absence": player["expected_absence"], "borrowed": player["borrowed"], "age": player["age"]})
    options.sort(key=lambda option: -option["stars"])
    bar = least_stars(options, len(group))
    return [option for option in options if option["stars"] >= bar and option["stars"] > 0]


def least_stars(options: list[dict[str, Any]], places: int) -> float:
    """What it takes to count as cover, from those who play here, the best first. Measured against the last of those who
    would start, not against one outstanding player."""
    return options[min(places, len(options)) - 1]["stars"] - GOOD_ENOUGH if options else 0


def _share_out(wanted: dict[str, int], covered: dict[str, list[dict[str, Any]]]) -> dict[int, str]:
    """Each player counts for one position, shared out so that as many places as possible are covered."""
    planned: dict[int, str] = {}

    def fill(position: str, asked: set[int]) -> bool:
        # Someone free first; otherwise take a player whose position finds somebody else.
        for option in sorted(covered[position], key=lambda option: option["id"] in planned):
            if option["id"] in asked or planned.get(option["id"]) == position:
                continue
            asked.add(option["id"])
            if option["id"] not in planned or fill(planned[option["id"]], asked):
                planned[option["id"]] = position
                return True
        return False

    for step in range(max(wanted.values(), default=0)):
        for position in sorted(wanted, key=lambda position: len(covered[position])):
            if step < wanted[position]:
                fill(position, set())
    return planned


def read(bridge: Bridge) -> tuple[Places, Players]:
    eleven = tactics.managed_tactic(bridge)["lineup"]
    slots = lineup.suitability(bridge)["slots"]
    places = [
        {"player_id": holder["id"], "position": holder["position_in_possession"], "stars": {row["id"]: _stars(row) for row in slot["players"]}}
        for holder, slot in zip(eleven, slots, strict=True)]
    return places, squad_state(bridge)


def squad_state(bridge: Bridge) -> Players:
    """Who is there, who can play and in what shape."""
    club = game.status(bridge).get("club")
    states = {state["id"]: state for state in condition.squad_condition(bridge)["players"]}
    players, everyone = {}, game.squad(bridge)["players"]
    # Only who is away with their national team may be back in time.
    day = game.next_match_day(bridge) if any(player.get("away_until") for player in everyone) else None
    for player in everyone:
        state = states.get(player["id"], {})
        loaned_out = bool(player["on_loan"] and player["contract_club"] == club)
        injured = bool(player["injured"] or state.get("injury"))
        not_eligible = game.misses(player, day)
        players[player["id"]] = {
            **{field: player[field] for field in ("id", "name", "age", "condition", "sharpness", "average_rating", "morale", "morale_value")},
            "loaned_out": loaned_out,
            "borrowed": bool(player["on_loan"] and not loaned_out),
            "injured": injured,
            **{field: (state.get("injury") or {}).get(field) for field in ("expected_absence", "shortest_absence_days")},
            "bans": state.get("bans") or [],
            "trialist": bool(player.get("trialist")),
            # For the next match, by the game's own word.
            "not_eligible": not_eligible, "away_until": player.get("away_until"),
            "minutes_14_days": (minutes := workload.minutes_played(state.get("match_load"))),
            "injury_risk_reason": state.get("injury_risk_reason"),
            # Nobody to rotate in: the workload check says to spare them.
            "much_played": (minutes or 0) >= workload.MANY_MINUTES,
            "available": not (loaned_out or injured or state.get("bans") or not_eligible),
        }
    return players


def why_out(state: dict[str, Any]) -> str | None:
    """Why a player of squad_state() can't play the next match, None if they can."""
    if state["available"]:
        return None
    return "injured" if state["injured"] else "away" if state["loaned_out"] else "banned" if state.get("bans") else state.get("not_eligible") or "banned"


def own(players: Players) -> Players:
    """Those the club can plan with: without the players on trial."""
    return {number: player for number, player in players.items() if not player.get("trialist")}


def _stars(row: dict[str, Any]) -> float | None:
    """The middle of what the game shows, over the phases it shows."""
    ranges = [row[field] for field in ("stars_in_possession", "stars_out_of_possession") if row.get(field)]
    return sum(sum(bounds) / len(bounds) for bounds in ranges) / len(ranges) if ranges else None


def _option(player: dict[str, Any] | None, place: dict[str, Any]) -> dict[str, Any] | None:
    if player is None:
        return None
    stars = place["stars"].get(player["id"])
    fields = ("id", "name", "condition", "sharpness", "average_rating", "morale", "morale_value")
    return {
        **{field: player[field] for field in fields},
        "stars": None if stars is None else round(stars, 2),
        "score": None if stars is None else round(stars + _shape(player), 2),
    }


def _shape(player: dict[str, Any]) -> float:
    """What today's shape is worth in stars."""
    form = max(-0.4, min(0.4, (player["average_rating"] - 6.8) / 2)) if player["average_rating"] else 0
    mood = (player["morale_value"] - 10) / 40 if player["morale_value"] else 0
    return tired(player) + rusty(player) + form + mood


def tired(player: dict[str, Any]) -> float:
    return -max(0, 90 - player["condition"]) / 20 if player["condition"] is not None else 0


def rusty(player: dict[str, Any]) -> float:
    return -max(0, 80 - player["sharpness"]) / 40 if player["sharpness"] is not None else 0
