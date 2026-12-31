"""An index from 0 to 100 for every role a player can play, for the squad and for those the scouts or the league offer.

What goes in is what the game shows the manager: the attributes it marks for the role, its stars for the role, the match
ratings and the training rating. How much each of them counts is our own guide value, not the game's."""

import time
from datetime import date, timedelta
from typing import Any

from . import club, condition, history, lineup, planning, player, profile, scouting, tactics, training, values
from .bridge import Bridge, BridgeError
from .game import squad, squad_rows, status
from .matches import number
from .scouting import POSITIONS

PHASES = {"in_possession": True, "out_of_possession": False}
WEIGHTS = {"attributes": 50, "stars": 25, "performance": 15, "training": 10}
# A key attribute counts as much as this many useful ones.
_KEY = 2
# With this many minutes a season's match rating counts in full, with fewer in proportion.
_FULL_MINUTES = 900
# What a match or training rating of 7.0 stands for. Better ones lift the index, worse ones lower it.
_SOLID = 60
# How long the squad's ratings serve as what others are compared with, in seconds.
_RECENT = 600
# From this many months before the end of a contract a player may agree terms with another club.
_TERMS_AHEAD = 6
# So many players without a match rating for the season before are enough to know that the game has none.
_ASKED = 3
_RATING = "PlayerTraining.TrainingRating"
_FORM = "LastFiveMatchesForm.LastFiveMatchesRating"
_NOW, _LATER = lineup.NOW, lineup.LATER
_NUMBERS = ("appearances", "minutes", "goals", "assists", "xg", "xa", "average_rating")
# Our names -> the game's, which all end in Per90.
_PER_90 = {
    "goals": "Goals", "assists": "Assists", "xg": "ExpectedGoals", "xa": "ExpectedAssists", "shots_on_target": "ShotsOnTarget",
    "key_passes": "KeyPasses", "chances_created": "ChancesCreated", "passes_attempted": "PassAttempts", "passes_completed": "PassCompleted",
    "progressive_passes": "ProgressivePasses", "crosses_completed": "CrossesCompleted", "dribbles": "DribblesMade",
    "tackles_won": "TacklesCompleted", "interceptions": "Interceptions", "headers_won": "HeadersCompleted", "clearances": "Clearances",
    "possession_won": "PossessionWon", "pressures_completed": "PressuresCompleted", "saves": "TotalSaves", "conceded": "Conceded",
    "clean_sheets": "CleanSheets", "goals_prevented": "ExpectedGoalsPrevented",
}
# What other teams' players can be asked besides ability. Injuries and loans decide who can play, the rest is for advice.
_FITNESS = ["IsInjured", "CurrentInjury", "LoanContract.IsValid", "Club.Name", "ContractClub.Name"]
_DETAILS = [
    "FullContract.StartDate", "FullContract.EndDate", "FullContract.Wage", "FullContract.AgreedPlayingTime", "FullContract.FutureAgreedPlayingTime",
    "TransferValueRange", "TransferStatusDetails", "ActiveInterestedClubsCount", "ActiveTransferOffersCount", "HomeGrownStatusText",
    "LoanContract.EndDate", "LoanContract.LoanClubWageContribution", "LoanContract.LoanPlayingMonthlyFee", "LoanContract.LoanOptions.List",
    "Appearances", "Minutes", "Goals", "Assists", "Condition", "ConditionString", "Sharpness", "SharpnessStatusDescription", "MoraleString"]
_SMALL_PRINT = {"contract_from", "future_agreed_playing_time", "home_grown", "condition", "sharpness_text", "goals", "assists"}
_FIRST = [("root", "Human"), ("list", "Team.Players"), ("contexts", True)]
_recent: dict[str, Any] = {}
_seasons: dict[Any, dict[str, Any] | None] = {}


def rate_squad(bridge: Bridge) -> dict[str, Any]:
    """The squad with the user's tactic. unread names what the plugin in the game is still too old for."""
    unread: list[str] = []
    history.record(bridge)
    marks, progress = profile.role_marks(), history.season_changes(bridge)
    states = planning.squad_state(bridge)
    seasons = {row["id"]: row for row in player.season(bridge)["players"]}
    trained = {row["values"].get("UniqueId"): row["values"].get(_RATING) for row in bridge.get("/get", [
        ("root", "Human"), ("list", "Team.TeamTraining.TrainingSquad"), ("ref", "Judge:Team.Manager"), ("contexts", True),
        ("props", f"UniqueId,{_RATING}")])["items"]}
    profiles = {raw.get("UniqueId"): raw for raw in lineup.with_stars(bridge, _FIRST, [row["values"] for row in bridge.get("/get", [
        *_FIRST, ("props", f"UniqueId,{_NOW},{_LATER},{_FORM}")])["items"]])}
    everyone = squad(bridge)["players"]
    attributes = squad_attributes(bridge)
    tactic = tactics.managed_tactic(bridge)
    places = _positions([one["positions"] for one in everyone]) | {
        name.split(" ")[0] for slot in tactic["lineup"] for phase in PHASES if (name := slot[f"position_{phase}"])}
    roles, stars = _role_stars(bridge, places, marks, [])
    lineup.with_stars(bridge, _FIRST, list(profiles.values()))  # as in _rate_team

    per_90 = _newer(lambda: _per_90(bridge, _FIRST), {}, unread, "per_90")
    earlier = _newer(lambda: _last_season(bridge, list(seasons)), {}, unread, "last_season")

    # Some of the squad belong to another team, where the game keeps their stars and training.
    others = [one["id"] for one in everyone if one["id"] not in profiles]
    for shown in _newer(lambda: _from_other_teams(bridge, set(others)), [], unread, "youth") if others else []:
        profiles[shown.get("UniqueId")] = shown
        trained[shown.get("UniqueId")] = shown.get(_RATING)

    players = []
    for one in everyone:
        season, shown, state = seasons.get(one["id"], {}), profiles.get(one["id"], {}), states[one["id"]]
        known = attributes.get(one["id"], {"values": {}, "rising": 0, "falling": 0})
        minutes = season.get("minutes") or 0
        rest = {
            "performance": _performance(season.get("average_rating")) if minutes else None,
            "training": _training(trained.get(one["id"])) if not state["loaned_out"] else None}
        weights = WEIGHTS | {"performance": WEIGHTS["performance"] * min(1, minutes / _FULL_MINUTES)}
        players.append({
            **{field: one[field] for field in ("id", "name", "age", "positions", "first_team_squad")},
            **{field: state[field] for field in ("available", "injured", "loaned_out", "borrowed")}, "out": planning.why_out(state),
            "stars": lineup.middle(shown.get(_NOW)), "potential_stars": lineup.middle(shown.get(_LATER)),
            "performance": None if rest["performance"] is None else round(rest["performance"]),
            "training_rating": round(trained[one["id"]], 1) if trained.get(one["id"]) and not state["loaned_out"] else None,
            "last_five_average": values.rating(shown.get(_FORM)),
            **{field: season.get(field) for field in _NUMBERS},
            "per_90": per_90.get(one["id"], {}) if minutes else {},
            "last_season": earlier.get(one["id"]),
            "development": progress.get(one["id"]),
            "rising": known["rising"], "falling": known["falling"],
            "attributes": known["values"],
            "roles": _rated(one["id"], known["values"], roles, stars, rest, weights),
        })
    result = {
        "unread": unread,
        **{f"formation_{phase}": tactic[f"formation_{phase}"] for phase in PHASES}, "tactic": tactic["name"], "lineup": tactic["lineup"], "weights": WEIGHTS,
        "roles": list(roles.values()), "attribute_names": _names(attributes), "players": players,
        "roles_without_attributes": sorted({role["role"] for role in roles.values() if not role["key"]})}
    _recent.update(bridge=bridge, career=_career(bridge), at=time.monotonic(), squad=result)
    return result


def ability_stars(bridge: Bridge, wanted: set[Any], unread: list[str]) -> dict[Any, tuple[float | None, float | None]]:
    """The coaches' stars for what players of the squad can do now and could one day, by player."""
    rows = lineup.with_stars(
        bridge, _FIRST, [row["values"] for row in bridge.get("/get", [*_FIRST, ("props", f"UniqueId,{_NOW},{_LATER}")])["items"]], wanted)
    if others := wanted - {raw.get("UniqueId") for raw in rows}:
        rows += _newer(lambda: _from_other_teams(bridge, others), [], unread, "youth")
    return {raw.get("UniqueId"): (lineup.middle(raw.get(_NOW)), lineup.middle(raw.get(_LATER))) for raw in rows}


def recent(bridge: Bridge) -> dict[str, Any]:
    """The squad as others are compared with it. Reading it takes the game a while, so what was read a moment ago will do."""
    if _recent.get("bridge") is bridge and time.monotonic() - _recent["at"] < _RECENT and _recent["career"] == _career(bridge):
        return _recent["squad"]
    return rate_squad(bridge)


def _career(bridge: Bridge) -> tuple[Any, ...]:
    now = status(bridge)
    return tuple(now.get(field) for field in ("manager", "club", "game_date"))


def _from_other_teams(bridge: Bridge, wanted: set[Any]) -> list[dict[str, Any]]:
    found: dict[Any, dict[str, Any]] = {}
    for _, source in _other_teams(bridge):
        if found.keys() >= wanted:
            break
        rows = [row["values"] for row in bridge.get("/get", [*source, ("props", f"UniqueId,{_NOW},{_LATER},{_RATING}")])["items"]]
        found |= {raw.get("UniqueId"): raw for raw in lineup.with_stars(bridge, source, rows, wanted) if raw.get("UniqueId") in wanted}
    return list(found.values())


def _other_teams(bridge: Bridge) -> list[tuple[str, list[tuple[str, Any]]]]:
    """The club's teams besides the user's own: a short name, and where their players are."""
    own = bridge.get("/get", [("root", "Human"), ("contexts", True), ("props", "Team.Name,Club.Name")])["values"]
    teams = bridge.get("/get", [("root", "Human"), ("list", "Club.Teams"), ("contexts", True), ("props", "Name,UniqueId")])["items"]
    names = [row["values"].get("Name") or "" for row in teams]
    return [(name.removeprefix(own.get("Club.Name") or "").strip() or name, [("root", "Human"), ("list", f"Club.Teams[{index}].Players"), ("contexts", True)])
            for index, name in enumerate(names) if name != own.get("Team.Name")]


def rate_youth(bridge: Bridge) -> dict[str, Any]:
    """The club's other teams, without those the squad already has. Bans aren't read."""
    unread: list[str] = []
    return _newer(lambda: _youth(bridge, unread), {"players": [], "roles": []}, unread, "youth") | {"unread": unread}


def _youth(bridge: Bridge, unread: list[str]) -> dict[str, Any]:
    marks = profile.role_marks()
    known = {raw.get("UniqueId") for _, raw in squad_rows(bridge, ["UniqueId"])[0]}
    everyone: dict[Any, dict[str, Any]] = {}
    roles: dict[Any, dict[str, Any]] = {}
    for team, source in _other_teams(bridge):
        rows = [raw for raw in _team_rows(bridge, source) if raw.get("UniqueId") not in known and raw.get("UniqueId") not in everyone]
        if not rows:
            continue
        players, found = _rate_team(bridge, rows, marks, source)
        roles |= found
        fitness = _newer(lambda: _by_id(bridge, source, _FITNESS), {}, unread, "youth_fitness")
        for one in players:
            state = fitness.get(one["id"], {})
            injured, away = bool(state.get("IsInjured")), _lent(state)
            everyone[one["id"]] = {key: value for key, value in one.items() if key != "names"} | {
                "team": team, "first_team_squad": False, "injured": injured, "loaned_out": away, "available": not (injured or away)}
    return {"players": list(everyone.values()), "roles": list(roles.values())}


def _by_id(bridge: Bridge, source: list[tuple[str, Any]], paths: list[str]) -> dict[Any, dict[str, Any]]:
    rows = bridge.get("/get", [*source, ("props", ",".join(["UniqueId", *paths]))])["items"]
    return {row["values"].get("UniqueId"): row["values"] for row in rows}


def _lent(raw: dict[str, Any]) -> bool:
    """Out on loan, not borrowed from another club."""
    return bool(raw.get("LoanContract.IsValid")) and raw.get("Club.Name") != raw.get("ContractClub.Name")


def _details(raw: dict[str, Any]) -> dict[str, Any]:
    """Contract, value, loan, playing time and fitness. The game doesn't seem to count youth matches: without minutes nothing is
    known, which isn't the same as never having played."""
    minutes = _amount(raw.get("Minutes")) or None
    state = condition.fitness(raw)
    return {
        **player.terms(raw),
        "loan": raw.get("LoanContract.IsValid") and {"club": raw.get("Club.Name"), "from": raw.get("ContractClub.Name")} | (player.loan(raw) or {}) or None,
        "minutes": minutes, **{field: _amount(raw.get(field.title())) if minutes else None for field in ("appearances", "goals", "assists")},
        **{field: state[field] for field in ("condition", "condition_text", "sharpness_text", "morale", "injury")}}


def _team_rows(bridge: Bridge, source: list[tuple[str, Any]], player_id: int | None = None) -> list[dict[str, Any]]:
    rows = [row["values"] for row in bridge.get("/get", [*source, *condition.ATTRIBUTE_CONTEXTS, ("props", ",".join([
        "UniqueId", "Name", "Age", "PositionCombinedString", "AverageRating", _NOW, _LATER, _RATING, condition.IS_KEEPER,
        *condition.ATTRIBUTE_PATHS]))])["items"]]
    return lineup.with_stars(bridge, [*source, *condition.ATTRIBUTE_CONTEXTS], [raw for raw in rows if player_id in (None, raw.get("UniqueId"))])


def _rate_team(
    bridge: Bridge, rows: list[dict[str, Any]], marks: dict[str, Any], source: list[tuple[str, Any]],
) -> tuple[list[dict[str, Any]], dict[Any, dict[str, Any]]]:
    """Players of one of the club's other teams, and the roles they were rated for."""
    roles, stars = _role_stars(bridge, _positions([raw.get("PositionCombinedString") for raw in rows]), marks, source, {raw.get("UniqueId") for raw in rows})
    # For those out on loan the game takes longer than one pause. By now it had the time the roles took.
    lineup.with_stars(bridge, [*source, *condition.ATTRIBUTE_CONTEXTS], rows)
    players = []
    for raw in rows:
        shown = _attributes(raw)
        players.append({
            "id": raw.get("UniqueId"), "name": raw.get("Name"), "age": raw.get("Age"), "positions": raw.get("PositionCombinedString"),
            "stars": lineup.middle(raw.get(_NOW)), "potential_stars": lineup.middle(raw.get(_LATER)),
            "average_rating": values.rating(raw.get("AverageRating")),
            "training_rating": round(raw[_RATING], 1) if raw.get(_RATING) else None,
            "rising": shown["rising"], "falling": shown["falling"], "attributes": shown["values"], "names": shown["names"],
            "roles": _rated(raw.get("UniqueId"), shown["values"], roles, stars, {"training": _training(raw.get(_RATING))}, WEIGHTS)})
    return players, roles


def other_team(bridge: Bridge, team: str, player_id: int | None = None) -> dict[str, Any]:
    """The club's second or youth team, each player with their best roles. With player_id one of them with everything known."""
    index, name = club.team_index(bridge, team)
    source = [("root", "Human"), ("list", f"Club.Teams[{index}].Players"), ("contexts", True)]
    rows = _team_rows(bridge, source, player_id)
    if player_id is not None and not rows:
        raise BridgeError(f"No player {player_id} in {name}; without player_id this lists the ids.")
    players, roles = _rate_team(bridge, rows, profile.role_marks(), source)
    unread: list[str] = []
    details = _newer(lambda: _by_id(bridge, source, [*_FITNESS, *_DETAILS]), {}, unread, "contracts_values_loans_minutes_fitness")
    squad_ids = {raw.get("UniqueId") for _, raw in squad_rows(bridge, ["UniqueId"])[0]}
    result = []
    for one in players:
        if one["id"] in squad_ids:
            one["in_first_team_squad_screen"] = True
        names, attributes = one.pop("names"), one.pop("attributes")
        one["roles"] = [
            {"name": roles[entry["phase"], entry["position"], entry["role"]]["name"]} | entry
            for entry in sorted(one["roles"], key=lambda entry: -entry["index"])]
        if player_id is not None:
            one["attributes"] = {names[number]: value for number, value in attributes.items()}
        if one["id"] in details:
            one |= _details(details[one["id"]])
        if player_id is None:
            # An assistant can only take in so much at once: a whole team gets one line per phase and no small print.
            best = {phase: next((entry for entry in one["roles"] if entry["phase"] == phase), None) for phase in PHASES}
            one["roles"] = {phase: f"{entry['position']} {entry['name']}: {entry['index']}" for phase, entry in best.items() if entry}
            one = {key: value for key, value in one.items() if key not in _SMALL_PRINT and value != 0 or key in ("stars", "potential_stars")}
        result.append({key: value for key, value in one.items() if value not in (None, [], {})})
    return {"team": name, "weights": WEIGHTS, "players": result} | ({"unread": unread} if unread else {})


def rate_scouted(bridge: Bridge) -> dict[str, Any]:
    """The scouts' players against the best of the user's own for the same role, by the attributes and stars both have."""
    own, marks = recent(bridge), profile.role_marks()
    source = [("root", "Human"), ("list", scouting.PLAYERS), ("contexts", True)]
    players = scouting.known_players(bridge)
    # Many of them are too little known for stars, so asking again would be for nothing.
    roles, stars = _role_stars(bridge, _positions([one["positions"] for one in players]), marks, source, again=False)
    unread: list[str] = []
    numbers = _newer(lambda: _per_90(bridge, source, ["Minutes", "Appearances", "AverageRating"]), {}, unread, "per_90")
    terms = scouting.reported_terms(bridge)
    prices = _budget(bridge, players)
    _free_soon(bridge, players)
    return _compared(own, [one | {"per_90": {}} | numbers.get(one["id"], {}) | terms.get(one["id"], {}) for one in players], roles, stars) | {"unread": unread} | prices


def rate_league(bridge: Bridge) -> dict[str, Any]:
    """The same for the other clubs of the league. The game shows no stars for their roles, so only attributes count."""
    own = recent(bridge)
    roles = {(role["phase"], role["position"], role["role"]): role for role in own["roles"]}
    players = scouting.league_players(bridge)
    prices = _budget(bridge, players)
    _free_soon(bridge, players)
    return _compared(own, players, roles, None) | prices


def rate_search(bridge: Bridge, position: str) -> dict[str, Any]:
    """The same for whom the game's player search finds for a position. Many of them are too little known for stars in a role."""
    if position not in POSITIONS:
        raise ValueError(f"position is one of {', '.join(POSITIONS)}")
    own = recent(bridge)
    roles = {(role["phase"], role["position"], role["role"]): role for role in own["roles"]}
    search = scouting.searched(bridge, position)
    prices = _budget(bridge, search["players"])
    _free_soon(bridge, search["players"])
    return _compared(own, search["players"], roles, None) | prices | {"found": search["found"], "interest": search["interest"]}


def best_roles(rated: dict[str, Any], position: str | None = None, role: str | None = None, phase: str = "in_possession", count: int = 3) -> dict[str, Any]:
    """What rate_squad() and the others found, short enough to read: each player's best roles only, the best player first."""
    if phase not in PHASES:
        raise ValueError(f"phase is one of {', '.join(PHASES)}")
    wanted = position.strip().upper() if position else None
    players = []
    for one in rated["players"]:
        found = [entry for entry in one["roles"] if entry["phase"] == phase and wanted in (None, entry["position"]) and role in (None, entry["role"])]
        if found:
            found.sort(key=lambda entry: -entry["index"])
            players.append({key: value for key, value in one.items() if key != "attributes"} | {"roles": found[:count]})
    players.sort(key=lambda one: -one["roles"][0]["index"])
    return {"weights": WEIGHTS, "roles_without_attributes": rated["roles_without_attributes"], "players": players}


def _budget(bridge: Bridge, players: list[dict[str, Any]]) -> dict[str, Any]:
    """The transfer budget, and on each player the upper end of the value, both in the user's currency."""
    budget, currency, rate = club.transfer_budget(bridge)
    for one in players:
        pounds = one.pop("pounds")
        one["value_up_to"] = None if pounds is None else round(pounds * rate)
    return {"transfer_budget": budget, "currency": currency}


def _free_soon(bridge: Bridge, players: list[dict[str, Any]]) -> None:
    """Sets free_from on each player: the day they cost no fee, if they may already agree terms with another club."""
    now = status(bridge).get("game_date")
    today = date.fromisoformat(now[:10]) if now else None
    for one in players:
        until = one.get("contract_until")
        end = date.fromisoformat(until[:10]) if until and today else None
        soon = end and today <= end and (end.year - today.year) * 12 + end.month - today.month - (end.day < today.day) < _TERMS_AHEAD
        one["free_from"] = (end + timedelta(days=1)).isoformat() if soon else None


def _compared(own: dict[str, Any], players: list[dict[str, Any]], roles: dict[Any, Any], stars: dict[Any, Any] | None) -> dict[str, Any]:
    result = []
    basis = "attributes" if stars is None else "base"
    best: dict[Any, tuple[int, dict[str, Any]]] = {}
    for one in own["players"]:
        if one["loaned_out"]:
            continue
        for entry in one["roles"]:
            key = entry["phase"], entry["position"], entry["role"]
            if entry[basis] is not None and entry[basis] > best.get(key, (-1, {}))[0]:
                best[key] = entry[basis], one
    for one in players:
        rated = _rated(one["id"], one["attributes"], roles, stars, {}, WEIGHTS, one["positions_played"])
        for entry in rated:
            value, holder = best.get((entry["phase"], entry["position"], entry["role"]), (None, None))
            entry["own_best"] = holder and {"id": holder["id"], "name": holder["name"], "index": value}
            entry["difference"] = None if holder is None else entry["index"] - value
        # Without the attributes that count nobody can be placed.
        rated = [entry for entry in rated if entry["attributes"] is not None]
        if rated:
            result.append({key: value for key, value in one.items() if key != "positions_played"} | {"roles": rated})
    return {
        "basis": "attributes" if stars is None else "attributes_and_stars", "roles": list(roles.values()),
        "attribute_names": own["attribute_names"], "looked_at": len(players), "players": result, "own": own["players"],
        "roles_without_attributes": own["roles_without_attributes"]}


def _rated(
    player_id: Any, attributes: dict[int, Any], roles: dict[Any, dict[str, Any]], stars: dict[Any, Any] | None, rest: dict[str, float | None],
    weights: dict[str, float], positions: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Every role the player can play. Where the game gives stars it says so itself, otherwise the positions do.
    Attributes and stars place a player. Match and training ratings only say how it goes at the player's own level, so they move
    the index by how far they are from a solid one and can't lift a youth player just for being there."""
    result = []
    for key, role in roles.items():
        shown = None if stars is None else stars[key].get(player_id)
        if shown is None and (stars is not None or role["position"] not in (positions or ())):
            continue
        parts = {"attributes": _fit(attributes, role), "stars": shown and sum(shown) * 10}
        base = _mix(parts)
        if base is None:
            continue
        index = base + sum((value - _SOLID) * weights[name] / 100 for name, value in rest.items() if value is not None)
        result.append({
            "phase": role["phase"], "position": role["position"], "role": role["role"], "index": round(max(0, min(100, index))),
            "base": round(base), "attributes": None if parts["attributes"] is None else round(parts["attributes"]),
            "stars": shown and sum(shown) / 2})
    return result


def _mix(parts: dict[str, float | None]) -> float | None:
    """What isn't known counts neither for nor against a player: the rest is shared out anew."""
    known = {name: value for name, value in parts.items() if value is not None}
    whole = sum(WEIGHTS[name] for name in known)
    return sum(value * WEIGHTS[name] for name, value in known.items()) / whole if whole else None


def _fit(attributes: dict[int, Any], role: dict[str, Any]) -> float | None:
    """The average of the marked attributes in per cent of 20. A range where the scouts aren't sure counts with its middle."""
    wanted = [(attribute, _KEY) for attribute in role["key"]] + [(attribute, 1) for attribute in role["useful"]]
    known = [(value, weight) for attribute, weight in wanted if (value := scouting.middle(attributes.get(attribute))) is not None]
    # A gap among the key ones would make a player look better or worse than the scouts can tell.
    if not role["key"] or any(scouting.middle(attributes.get(attribute)) is None for attribute in role["key"]):
        return None
    return sum(value * weight for value, weight in known) / sum(weight for _, weight in known) * 5


def _performance(rating: float | None) -> float | None:
    """A match rating of 7.0 is a solid season and stands for 60, like an attribute of 12."""
    return None if not rating else max(0, min(100, _SOLID + (rating - 7) * 40))


def _training(rating: float | None) -> float | None:
    """A training rating of 7.0 stands for 60 as well."""
    return None if not rating else max(0, min(100, _SOLID + (rating - 7) * 20))


def _role_stars(
    bridge: Bridge, places: set[str], marks: dict[str, Any], source: list[tuple[str, Any]], wanted: set[Any] | None = None, again: bool = True,
) -> tuple[dict[Any, dict[str, Any]], dict[Any, dict[Any, Any]]]:
    """The roles of these positions with what the game marks for them, and the stars of everyone who can play them. The game lists
    only roles a player can play, so one without stars isn't worked out yet: with again it's asked once more, for the wanted players."""
    def read(position: str, with_ball: bool) -> list[dict[str, Any]]:
        contexts = [("ctx", f"PositionMask:u:{1 << POSITIONS[position]}"), ("ctx", f"InPossession:{str(with_ball).lower()}")]
        props = ["UniqueId", lineup.ROLES]
        return [row["values"] for row in bridge.get("/get", [*source, *contexts, ("props", ",".join(props))])["items"]] if source \
            else [raw for _, raw in squad_rows(bridge, props, contexts)[0]]

    tables = {(phase, position): read(position, with_ball) for position in POSITIONS if position in places for phase, with_ball in PHASES.items()}
    unrated = [key for key, rows in tables.items() if again and any(
        lineup.stars_of(shown.get("CurrentAbilityStars")) is None
        for raw in rows if wanted is None or raw.get("UniqueId") in wanted for shown in raw.get(lineup.ROLES) or [])]
    if unrated:
        time.sleep(lineup.PAUSE)
        tables |= {(phase, position): read(position, PHASES[phase]) for phase, position in unrated}

    roles: dict[Any, dict[str, Any]] = {}
    stars: dict[Any, dict[Any, Any]] = {}
    for (phase, position), rows in tables.items():
        for raw in rows:
            for shown in raw.get(lineup.ROLES) or []:
                role = values.role(bridge, shown.get("TacticsRoleID"), PHASES[phase])
                if role is None:
                    continue
                key = phase, position, role
                marked = marks[phase].get(role, {"key": [], "useful": []})
                roles.setdefault(key, {
                    "phase": phase, "position": position, "role": role, "name": shown.get("TacticsRoleName") or role,
                    "short": shown.get("ShortName") or role, "key": marked["key"], "useful": marked["useful"]})
                rated = stars.setdefault(key, {})
                if (found := lineup.stars_of(shown.get("CurrentAbilityStars"))) is not None:
                    rated[raw.get("UniqueId")] = found
    return roles, stars


def _newer(read: Any, otherwise: Any, unread: list[str], name: str) -> Any:
    """A plugin built before a read was added refuses it. The rest of the answer doesn't have to wait for the next build."""
    try:
        return read()
    except BridgeError as error:
        if "checked reads" not in str(error):
            raise
        unread.append(name)
        return otherwise


def _per_90(bridge: Bridge, source: list[tuple[str, Any]], more: list[str] | None = None) -> dict[Any, dict[str, Any]]:
    """The game's figures per 90 minutes; with more, the minutes behind them as well."""
    rows = bridge.get("/get", [*source, ("props", ",".join(["UniqueId", *(more or []), *(f"{name}Per90" for name in _PER_90.values())]))])["items"]
    result = {}
    for raw in (row["values"] for row in rows):
        shown = {field: round(value, 2) for field, name in _PER_90.items() if (value := _amount(raw.get(f"{name}Per90"))) is not None}
        if more:
            minutes = _amount(raw.get("Minutes")) or 0
            shown = {"per_90": shown if minutes else {}, "minutes": minutes, "appearances": _amount(raw.get("Appearances")),
                     "average_rating": values.rating(raw.get("AverageRating"))}
        result[raw.get("UniqueId")] = shown
    return result


def _amount(value: Any) -> float | None:
    return number(value.get("PropertyValue") if isinstance(value, dict) else value)


def _last_season(bridge: Bridge, players: list[Any]) -> dict[Any, dict[str, Any]]:
    """Match rating and appearances in the season before, over all clubs of a player. The game takes a second per player, so
    what is over is asked for once. It has no ratings for the time before a career began."""
    today = str(bridge.get("/get", [("root", "game"), ("contexts", True), ("props", "CurrentGameDate")])["values"].get("CurrentGameDate"))
    year = int(today[:4]) - (today[5:7] < "07")
    career = _career(bridge)[:2]
    silent = 0
    for player_id in players:
        key = (*career, year, player_id)
        if key in _seasons:
            continue
        if silent >= _ASKED:
            break
        rows = [row["values"] for row in bridge.get("/get", [
            ("root", "Human"), ("list", f"Team.Players[UniqueId={player_id}].CareerStatsPerSeason"), ("contexts", True),
            ("props", "SeasonYear,Appearances,AverageRating")])["items"]]
        _seasons[key] = None
        # Leagues that play from spring to autumn may name a single year.
        seasons = (f"{year - 1}"[2:] + "-" + f"{year}"[2:], str(year - 1))
        played = [(_amount(raw.get("AverageRating")), games) for raw in rows
                  if raw.get("SeasonYear") in seasons and (games := player.count(raw.get("Appearances")))]
        rated = [(rating, games) for rating, games in played if rating]
        if rated:
            games = sum(count for _, count in rated)
            _seasons[key] = {"average_rating": values.rating(sum(rating * count for rating, count in rated) / games), "appearances": games}
            silent = 0
        elif played:
            silent += 1
    return {player_id: found for player_id in players if (found := _seasons.get((*career, year, player_id)))}


def _positions(shown: list[str | None]) -> set[str]:
    """The positions somebody plays. In a language they can't be read in, all of them."""
    found = [values.positions(text) for text in shown]
    return set().union(*found) if all(found) else set(POSITIONS)


def squad_attributes(bridge: Bridge) -> dict[Any, dict[str, Any]]:
    """What the game shows of each player's attributes, and how many of its arrows point up and down."""
    rows, _ = squad_rows(bridge, ["UniqueId", condition.IS_KEEPER, *condition.ATTRIBUTE_PATHS], condition.ATTRIBUTE_CONTEXTS)
    return {raw.get("UniqueId"): _attributes(raw) for _, raw in rows}


def _attributes(raw: dict[str, Any]) -> dict[str, Any]:
    shown = [condition.attribute(item) for path in condition.attribute_groups(raw).values() for item in raw.get(path) or []]
    levels = [item["improvement_level"] or 0 for item in shown]
    return {
        "values": {item["attribute_id"]: item["value"] for item in shown}, "names": {item["attribute_id"]: item["name"] for item in shown},
        "rising": sum(level > 0 for level in levels), "falling": sum(level < 0 for level in levels)}


def _names(attributes: dict[Any, dict[str, Any]]) -> dict[int, str]:
    return {number: name for one in attributes.values() for number, name in one["names"].items()}
