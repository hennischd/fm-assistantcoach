"""What becomes of the squad in the next two years: which positions lose players, and who of the club could step up.

Everything comes from what the game shows the manager: contracts, loans, age and the coaches' stars. From which age a player
counts as too old and how fast a young one grows are our own rules of thumb. Nothing is changed in the game."""

from datetime import date
from typing import Any

from . import game, planning, player, ratings
from .bridge import Bridge, BridgeError

YEARS = (1, 2)
REASONS = ["contract", "loan", "age"]
STEPS = ["renew", "loan", "develop", "sign"]
_YEAR = 365
# At this age we no longer plan with a player. Goalkeepers last longer.
_TOO_OLD, _TOO_OLD_KEEPER = 32, 36
# The most stars a player gains in a year, however far away their potential is.
_GROWTH_PER_YEAR = 0.5
_MOST_SUCCESSORS = 3


def outlook(bridge: Bridge, known: tuple[planning.Places, planning.Players] | None = None, signed: dict[Any, dict[str, Any]] | None = None) -> dict[str, Any]:
    """The cover of planning.planning() today, in one year and in two, the most pressing position first. known, from
    planning.read(), and signed, the contracts by player, spare the game a second read."""
    places, everyone = known or planning.read(bridge)
    squad = planning.own(everyone)
    today = day(game.status(bridge).get("game_date"))
    unreadable, unread = [], []
    if signed is None:
        try:
            signed = {one["id"]: one for one in player.contracts(bridge)["players"]}
        except BridgeError:
            signed, unreadable = {}, ["contracts"]
    try:
        ability = ratings.ability_stars(bridge, set(squad), unread)
    except BridgeError:
        ability = {}
    if unread or not ability:
        unreadable.append("potential")

    groups, depth = planning.grouped(places), planning.depth(places, squad)
    counts_at = {option["id"]: entry["position"] for entry in depth for option in entry["players"]}
    players = {number: prospects(one, signed.get(number, {}), ability.get(number, (None, None)), today, _keeper(number, places))
               | {"counts_at": counts_at.get(number)} for number, one in squad.items()}
    positions = [_position(entry, groups[entry["position"] or ""], players) for entry in depth]
    positions.sort(key=_pressing)
    return {
        "game_date": today and today.isoformat(), "positions": positions, "players": list(players.values()), "unreadable": unreadable,
        "on_trial": [one["name"] for number, one in everyone.items() if number not in squad],
        "guide": {"too_old": _TOO_OLD, "too_old_keeper": _TOO_OLD_KEEPER, "growth_per_year": _GROWTH_PER_YEAR}}


def prospects(one: dict[str, Any], signed: dict[str, Any], ability: tuple[float | None, float | None], today: date | None, keeper: bool) -> dict[str, Any]:
    """How long the club can plan with a player and how far they may still grow. one is a player of planning.squad_state(),
    signed theirs of player.contracts(), empty if the game doesn't tell."""
    loan, now, later = signed.get("loan") or {}, *ability
    leaving = []
    if one["borrowed"]:
        # Without a date it's still a loan, and those rarely last longer.
        year = _within(loan.get("until"), today) if loan.get("until") else YEARS[0]
        if year:
            leaving.append({"reason": "loan", "year": year, "date": loan.get("until"), "buy_option": buy_option(loan)})
    elif year := _within(signed.get("contract_until"), today):
        leaving.append({"reason": "contract", "year": year, "date": signed["contract_until"]})
    limit = _TOO_OLD_KEEPER if keeper else _TOO_OLD
    if not one["borrowed"] and one["age"] and (year := next((year for year in YEARS if one["age"] + year >= limit), None)):
        leaving.append({"reason": "age", "year": year, "age": one["age"] + year})
    return {
        **{field: one[field] for field in ("id", "name", "age", "injured", "expected_absence", "borrowed", "loaned_out")},
        "contract_until": signed.get("contract_until"), "loan_until": loan.get("until"),
        "ability_stars": now, "potential_stars": later,
        "growth": None if now is None or later is None else max(0, later - now),
        "leaving": leaving,
    }


def buy_option(loan: dict[str, Any] | None) -> str | None:
    """Of a loan's options the one about money, as the game words it; the others name a position or a role."""
    options = (loan or {}).get("options", [])
    return next((f"{option['name']}: {option['value']}" for option in options if any(sign in (option["value"] or "") for sign in "€£$")), None)


def lost_in(prospect: dict[str, Any]) -> int | None:
    """The year by which the club can no longer plan with a player, None if they stay beyond the last."""
    return min((one["year"] for one in prospect["leaving"]), default=None)


def steps_up(one: dict[str, Any], positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Where a player who will still be here can close a gap that opens within two years. now: the gap is there today, and
    they are among the next in line for it."""
    result = []
    for entry in positions if lost_in(one) is None else []:
        if entry["covered"][-1] < entry["wanted"] and any(other["id"] == one["id"] for other in entry["successors"]):
            missing = max(0, entry["wanted"] - entry["covered"][0])
            here = [other["id"] for other in entry["successors"] if other["counts_at"] is None and not other["loaned_out"]]
            result.append({"position": entry["position"], "now": one["id"] in here[:missing]})
    return result


def _position(entry: dict[str, Any], group: planning.Places, players: dict[Any, dict[str, Any]]) -> dict[str, Any]:
    years = [lost_in(players[option["id"]]) for option in entry["players"]]
    covered = [len(years), *(sum(lost is None or lost > year for lost in years) for year in YEARS)]
    leaving = [players[option["id"]] | {"stars": option["stars"]} for option, lost in zip(entry["players"], years, strict=True) if lost]
    leaving.sort(key=lambda one: (lost_in(one), -one["stars"]))
    successors = _successors(entry, group, players)
    missing = entry["wanted"] - covered[-1]
    # What can be settled with a signature. Too old is too old.
    renew = [one for one in leaving if [why["reason"] for why in one["leaving"]] == ["contract"]]
    steps = {
        "renew": bool(renew),
        "loan": any(one["borrowed"] for one in leaving),
        "develop": missing > 0 and bool(successors),
        # Who is counted elsewhere would leave a hole there.
        "sign": missing > len(renew) + sum(one["counts_at"] is None for one in successors),
    }
    return entry | {"covered": covered, "leaving": leaving, "successors": successors, "steps": [step for step in STEPS if steps[step]]}


def _successors(entry: dict[str, Any], group: planning.Places, players: dict[Any, dict[str, Any]]) -> list[dict[str, Any]]:
    """Who of the club isn't counted here, but is good enough for this position or may be within two years."""
    here = {option["id"] for option in entry["players"]}
    rated = {number: max(stars) for number in players if (stars := [found for place in group if (found := place["stars"].get(number))])}
    playing = sorted(({"stars": stars} for number, stars in rated.items() if not players[number]["loaned_out"]), key=lambda one: -one["stars"])
    bar = planning.least_stars(playing, entry["places"])
    result = []
    for number, stars in rated.items():
        one = players[number]
        if number in here or one["borrowed"] or any(why["reason"] == "age" for why in one["leaving"]):
            continue
        expected = min(5, stars + min(one["growth"] or 0, YEARS[-1] * _GROWTH_PER_YEAR))
        if expected >= bar:
            result.append(one | {"stars": round(stars, 2), "expected_stars": round(expected, 2), "ready": stars >= bar})
    result.sort(key=lambda one: (one["counts_at"] is not None, not one["ready"], -one["expected_stars"], one["age"] or 0))
    return result[:_MOST_SUCCESSORS]


def _pressing(position: dict[str, Any]) -> tuple[int, float]:
    """Too few to fill the places in one year, in two, then too little cover."""
    _, soon, later = position["covered"]
    places, wanted = position["places"], position["wanted"]
    return 0 if soon < places else 1 if later < places else 2 if later < wanted else 3, later / wanted


def _keeper(number: Any, places: planning.Places) -> bool:
    return {place["position"] for place in places if place["stars"].get(number) is not None} == {"GK"}


def _within(value: str | None, today: date | None) -> int | None:
    until = day(value)
    return next((year for year in YEARS if (until - today).days <= year * _YEAR), None) if until and today else None


def day(value: str | None) -> date | None:
    return date.fromisoformat(value[:10]) if value else None
