"""What the user's scouts have found, and which of the players known to them would help the user's tactic.

Only searched() changes something in the game, the filter of its player search. Everything else just reads."""

import time
from typing import Any

from . import condition, lineup, profile, tactics, values
from .bridge import Bridge, BridgeError
from .game import open_properties
from .league import TEAMS

PLAYERS = "ScoutingCentreActions.Players"
# The game's bit for each position. The sweeper is left out, the game doesn't use that position any more.
POSITIONS = {"GK": 0, "DR": 2, "DL": 3, "DC": 4, "WBR": 5, "WBL": 6, "DM": 7, "MR": 8, "ML": 9, "MC": 10, "AMR": 11, "AML": 12, "AMC": 13, "ST": 14}
_SEARCH, _PAGE = "HumanPersonSearch.PersonList", 200
# The game fills the list in steps, and the first look may still show the last search. It took two seconds when tried.
_WAIT, _TRIES = 2, 12
# Reading a player takes the game about 20 ms.
_MOST = 1000
_FOCUSES = "ScoutingInfo.RecruitmentFocusesList"
_REPORT = "PlayerReportForContextTeam"
_IDENTITY = ["UniqueId", "Name", "Age", "PositionCombinedString", "Club.Name", "TransferValueRange", "FullContract.EndDate"]
_OPINION = ["ScoutRecommendation", "ScoutCurrentAbilityStarRange", "ScoutPotentialAbilityStarRange"]
_COUNTS = {
    "recommended": "RecommendedPlayerCount", "highly_recommended": "HighlyRecommendedPlayersCount", "reports_requested": "RequestedReportsCount",
    "offered_by_agents": "AgentOffersCount",
}
_INTEREST = {"in_a_transfer": "ExpectedTransferInterest", "in_a_loan": "ExpectedLoanInterest"}
_PHASES = {"in_possession": True, "out_of_possession": False}


def found(bridge: Bridge) -> dict[str, Any]:
    """The players of the scouting centre with what the scouts say about them."""
    counts = bridge.get("/get", [("root", "Human"), ("base", "ScoutingCentreActions.ScoutingCentreCounts"), ("contexts", True), (
        "props", ",".join(_COUNTS.values()))])["values"]
    scouted = bridge.get("/get", [("root", "Human"), ("ctx", "IsPlayerRecruitment:true"), ("contexts", True), (
        "props", "HumanScoutedPlayersCount")])["values"]
    own = _own_club(bridge)
    rows = bridge.get("/get", [("root", "Human"), ("list", PLAYERS), ("contexts", True), ("props", ",".join([
        *_IDENTITY, *_OPINION, "Nation.Name", "ScoutingKnowledgeLevel", "IsShortlisted", "IsBeingScouted", "DaysSinceLastScouted",
        "ScoutedMinWage", "ScoutedMaxWage", "ScoutedBestPosition", "ScoutedBestRole", "ScoutedBestRoleOop", "ScoutedStrongestArea",
        "ScoutedWeakestArea", *(f"{_REPORT}.{path}" for path in (
            "ScoutedReportBasicInfo.DateCreated", "ScoutedReportBasicInfo.ReportProvider.Name", "ScoutedCurrentAbilityInfo.ShortString",
            "ScoutedPotentialAbilityInfo.ShortString", "ScoutedProConsList", "ScoutedTransferInfo"))]))])["items"]
    return {
        "scouted_players": scouted.get("HumanScoutedPlayersCount"),
        **{field: counts.get(path) for field, path in _COUNTS.items()},
        "players": [_found(bridge, row["values"]) for row in rows if row["values"].get("Club.Name") != own],
    } | _left_open(rows)


def _own_club(bridge: Bridge) -> str | None:
    """The scouting centre lists players on loan at the user's club too, under that club's name."""
    return bridge.get("/get", [("root", "Human"), ("props", "Club.Name")])["values"].get("Club.Name")


def _terms(raw: dict[str, Any]) -> dict[str, Any]:
    terms = raw.get(f"{_REPORT}.ScoutedTransferInfo") or {}
    return {
        "wage_demand": [values.shown(raw.get("ScoutedMinWage")), values.shown(raw.get("ScoutedMaxWage"))],
        "interest": {field: values.text((terms.get(path) or {}).get("ShortString")) for field, path in _INTEREST.items()},
        "cons": [text for item in (raw.get(f"{_REPORT}.ScoutedProConsList") or {}).get("ConsList") or [] if (text := values.text(item.get("ProConsLongString")))],
    }


def _found(bridge: Bridge, raw: dict[str, Any]) -> dict[str, Any]:
    verdicts, terms = raw.get(f"{_REPORT}.ScoutedProConsList") or {}, _terms(raw)
    return {
        **_identity(raw),
        "knowledge": values.text((raw.get("ScoutingKnowledgeLevel") or {}).get("Text")),
        "days_since_scouted": values.shown(raw.get("DaysSinceLastScouted")),
        "being_scouted": raw.get("IsBeingScouted"),
        "shortlisted": raw.get("IsShortlisted"),
        "wage_demand": terms["wage_demand"],
        "best_position": values.position(raw.get("ScoutedBestPosition")),
        "best_role_in_possession": values.role(bridge, raw.get("ScoutedBestRole"), True),
        "best_role_out_of_possession": values.role(bridge, raw.get("ScoutedBestRoleOop"), False),
        "strongest": values.text(raw.get("ScoutedStrongestArea")),
        "weakest": values.text(raw.get("ScoutedWeakestArea")),
        "report": {
            "date": values.text(raw.get(f"{_REPORT}.ScoutedReportBasicInfo.DateCreated")),
            "by": raw.get(f"{_REPORT}.ScoutedReportBasicInfo.ReportProvider.Name"),
            "now": values.text(raw.get(f"{_REPORT}.ScoutedCurrentAbilityInfo.ShortString")),
            "later": values.text(raw.get(f"{_REPORT}.ScoutedPotentialAbilityInfo.ShortString")),
            "pros": [values.text(item.get("ProConsLongString")) for item in verdicts.get("ProsList") or []],
            "cons": [values.text(item.get("ProConsLongString")) for item in verdicts.get("ConsList") or []],
        },
        "interest": terms["interest"],
    }


def focuses(bridge: Bridge) -> dict[str, Any]:
    """The recruitment focuses, who works on them and whom they brought up."""
    rows = bridge.get("/get", [("root", "Human"), ("list", _FOCUSES), ("contexts", True), ("props", ",".join([
        "Name", "FocusStatusString", "RecruitmentFocusRecommendationString", "RecruitmentFocusAreasListString",
        "RecruitmentFocusScoutsListString", "MinAgeValue", "MaxAgeValue", "RecommendedPlayerPoolCount", "CurrentPlayerPoolCount",
        "NearMissPlayerPoolCount"]))])["items"]
    scouts = bridge.get("/get", [("root", "Human"), ("list", "Club.Scouts"), ("contexts", True), ("props", "UniqueId,Name,JobString")])["items"]
    result = []
    for index, raw in enumerate(row["values"] for row in rows):
        recommended = bridge.get("/get", [("root", "Human"), ("list", f"{_FOCUSES}[{index}].RecommendedPlayerPool"), ("contexts", True), (
            "props", "UniqueId,Name")])["items"] if raw.get("RecommendedPlayerPoolCount") else []
        result.append({
            "name": raw.get("Name"),
            "status": values.text(raw.get("FocusStatusString")),
            "areas": values.text(raw.get("RecruitmentFocusAreasListString")),
            "scouts": values.text(raw.get("RecruitmentFocusScoutsListString")),
            "ages": [values.shown(raw.get("MinAgeValue")), values.shown(raw.get("MaxAgeValue"))],
            "looked_at": raw.get("CurrentPlayerPoolCount"),
            "near_misses": raw.get("NearMissPlayerPoolCount"),
            "advice": values.text(raw.get("RecruitmentFocusRecommendationString")),
            "recommended": [{"id": row["values"].get("UniqueId"), "name": row["values"].get("Name")} for row in recommended],
        })
    return {"focuses": result, "scouts": [
        {"id": raw.get("UniqueId"), "name": raw.get("Name"), "job": raw.get("JobString")} for raw in (row["values"] for row in scouts)]}


def recommendations(bridge: Bridge, position: str | None = None, include_league: bool = True, limit: int = 3) -> dict[str, Any]:
    """For each place of the tactic, players who'd be no worse there than whoever holds it now."""
    tactic, suited = tactics.managed_tactic(bridge), lineup.suitability(bridge)
    profiles = profile.search_profiles(bridge, tactic, suited)
    wanted = {found["place"]: found for found in profiles["profiles"]}
    places = [
        (index, slot) for index, slot in enumerate(tactic["lineup"])
        if position is None or _base(slot["position_in_possession"]) == position.strip().upper()]
    budget = _budget(bridge)

    scouted, tables, left_open = _scouted(bridge, budget) if places else ([], {}, {})
    league = _league(bridge, budget) if places and include_league else []
    result = []
    for index, slot in places:
        holder = next((_mean(row) for row in suited["slots"][index]["players"] if row["id"] == slot["id"]), None)
        profiled = wanted.get(index)
        rated = [
            player | {"stars_here": stars, **_attributes_met(player, profiled)} for player in scouted
            if (stars := tables.get((index, player["id"]))) is not None and stars >= (holder or 0)]
        rated.sort(key=lambda player: (-player["stars_here"], -(player["key_attributes_met"] or 0)))
        base = _base(slot["position_in_possession"])
        # Another club's players come without stars for a role, so their attributes have to speak for them.
        others = [
            player | met for player in league
            if base in player["positions_played"] and (met := _attributes_met(player, profiled))["key_attributes_met"] is not None
            and met["key_attributes_met"] >= profiled["match_at_least"] and (player["stars"] or 0) >= (holder or 0)]
        others.sort(key=lambda player: (-player["key_attributes_met"], -(player["stars"] or 0)))
        result.append({
            **{field: slot[field] for phase in _PHASES for field in (f"position_{phase}", f"role_{phase}")},
            "holder": slot["name"],
            "holder_stars": holder,
            "from_scouts": [_public(player) for player in rated[:limit]],
            "from_league": [_public(player) for player in others[:limit]],
        })
    return {
        "places": result, "scouted_players_compared": len(scouted), "league_players_compared": len(league),
        "missing_roles": profiles["missing_roles"]} | left_open


def known_players(bridge: Bridge) -> list[dict[str, Any]]:
    """The scouting centre's players with what is known of their attributes."""
    return _known(bridge, _budget(bridge))[0]


def reported_terms(bridge: Bridge) -> dict[Any, dict[str, Any]]:
    """What the scouts say about signing each player of the scouting centre: wage, interest and what speaks against them."""
    rows = bridge.get("/get", [("root", "Human"), ("list", PLAYERS), ("contexts", True), ("props", ",".join([
        "UniqueId", "ScoutedMinWage", "ScoutedMaxWage", f"{_REPORT}.ScoutedProConsList", f"{_REPORT}.ScoutedTransferInfo"]))])["items"]
    return {raw.get("UniqueId"): _terms(raw) for raw in (row["values"] for row in rows)}


def league_players(bridge: Bridge) -> list[dict[str, Any]]:
    """The same for the players of the league's other clubs, without goalkeepers."""
    return _league(bridge, _budget(bridge))


def searched(bridge: Bridge, position: str) -> dict[str, Any]:
    """Whom the game's player search finds for a position such as "DC", all over the world. Replaces the filter the user
    had set there. How interested a player has to be is a setting of the search that stays, so it's given back too."""
    bridge.search_players(1 << POSITIONS[position])
    source = [("root", "Human"), ("list", _SEARCH), ("contexts", True), ("ctx", "Type:1")]
    total = None
    for _ in range(_TRIES):
        time.sleep(_WAIT)
        page = bridge.get("/get", [*source, ("skip", 0), ("take", _PAGE), ("props", "UniqueId,PositionCombinedString")])
        shown = [values.positions(row["values"].get("PositionCombinedString")) for row in page["items"]]
        # Anybody who doesn't play there is left over from the last search.
        if page["total"] == total and all(position in played for played in shown if played):
            break
        total = page["total"]
    else:
        raise BridgeError(f"The player search isn't complete yet, it lists {total} players. Wait a moment and try again.")
    own, budget = _own_club(bridge), _budget(bridge)
    players = []
    for skip in range(0, min(total or 0, _MOST), _PAGE):
        rows = bridge.get("/get", [*source, *condition.ATTRIBUTE_CONTEXTS, ("skip", skip), ("take", _PAGE), ("props", ",".join([
            *_IDENTITY, *_OPINION, "ScoutingKnowledgeLevel", "IsPlayer", *condition.ATTRIBUTE_PATHS]))])["items"]
        for raw in (row["values"] for row in rows):
            if not raw.get("IsPlayer") or raw.get("Club.Name") == own:
                continue
            known = raw.get("ScoutingKnowledgeLevel") or {}
            player = _candidate(raw, budget) | {
                "knowledge": None if (known.get("ActualValue") or 0) >= (known.get("MaxValue") or 0) else values.text(known.get("Text"))}
            if player["club"] is None:
                player |= {"within_transfer_budget": True, "pounds": 0}
            players.append(player)
    interest = bridge.get("/get", [("root", "Human"), ("base", "HumanPersonSearch"), ("contexts", True), ("ctx", "Type:1"), (
        "props", "PlayerInterestTypeString,PlayerInterestLevelString")])["values"]
    return {
        "found": total, "players": players,
        "interest": [text for path in ("PlayerInterestTypeString", "PlayerInterestLevelString") if (text := values.text(interest.get(path)))]}


def _budget(bridge: Bridge) -> int | None:
    return bridge.get("/get", [("root", "Human"), ("base", "Club"), ("contexts", True), ("props", "TransferBudget")])["values"].get("TransferBudget")


def _known(bridge: Bridge, budget: int | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = bridge.get("/get", [("root", "Human"), ("list", PLAYERS), ("contexts", True), *condition.ATTRIBUTE_CONTEXTS, (
        "props", ",".join([*_IDENTITY, *_OPINION, "Nation.Name", *condition.ATTRIBUTE_PATHS]))])["items"]
    own = _own_club(bridge)
    players = [_candidate(row["values"], budget) for row in rows if row["values"].get("Club.Name") != own]
    for player in players:
        if player["club"] is None:
            player |= {"within_transfer_budget": True, "pounds": 0}
    return players, rows


def _scouted(bridge: Bridge, budget: int | None) -> tuple[list[dict[str, Any]], dict[Any, float], dict[str, Any]]:
    """The scouting centre's players, and their stars per place of the tactic (its index) and player."""
    source = [("root", "Human"), ("list", PLAYERS), ("contexts", True)]
    players, rows = _known(bridge, budget)
    phases = {phase: tactics.phase(bridge, with_ball)[1] for phase, with_ball in _PHASES.items()}
    tables: dict[Any, Any] = {}
    stars: dict[Any, float] = {}
    for index, slots in enumerate(zip(*phases.values(), strict=True)):
        found = []
        for (phase, with_ball), slot in zip(_PHASES.items(), slots, strict=True):
            place = lineup.position_of(slot)
            if place and (place, phase) not in tables:
                tables[place, phase] = lineup.role_stars(bridge.get("/get", [
                    *source, ("ctx", f"PositionMask:u:{place}"), ("ctx", f"InPossession:{str(with_ball).lower()}"),
                    ("props", f"UniqueId,{lineup.ROLES}")])["items"])
            found.append({
                player: roles.get(slot.get("RoleValue")) for player, roles in tables.get((place, phase), {}).items()})
        for player in players:
            ranges = [table.get(player["id"]) for table in found]
            if None not in ranges:
                stars[index, player["id"]] = round(sum(map(sum, ranges)) / 4, 2)
    return players, stars, _left_open(rows)


def _league(bridge: Bridge, budget: int | None) -> list[dict[str, Any]]:
    own = bridge.get("/get", [("root", "Human"), ("contexts", True), ("props", "Team.UniqueId")])["values"].get("Team.UniqueId")
    teams = bridge.get("/get", [("root", "Human"), ("list", TEAMS), ("contexts", True), ("props", "UniqueId,Name")])["items"]
    # Goalkeepers are left out: what makes one isn't among the attributes read here.
    groups = [path for path in condition.ATTRIBUTES.values() if path != "AttributesSetPieces"]
    players = []
    for index, team in enumerate(teams):
        if team["values"].get("UniqueId") == own:
            continue
        rows = bridge.get("/get", [("root", "Human"), ("list", f"{TEAMS}[{index}].Players"), ("contexts", True), *condition.ATTRIBUTE_CONTEXTS, (
            "props", ",".join([path for path in [*_IDENTITY, *_OPINION, "Nation.Name"] if path != "Club.Name"] + groups))])["items"]
        players += [_candidate(row["values"], budget) | {"club": team["values"].get("Name")} for row in rows]
    return players


def _identity(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": raw.get("UniqueId"), "name": raw.get("Name"), "age": raw.get("Age"), "club": raw.get("Club.Name"),
        "positions": raw.get("PositionCombinedString"),
        # Left open for whom the player search finds: it isn't on the list of checked reads there.
        "nation": raw.get("Nation.Name"),
        "recommendation": values.text(raw.get("ScoutRecommendation")),
        "stars": lineup.middle(raw.get("ScoutCurrentAbilityStarRange")),
        "potential_stars": lineup.middle(raw.get("ScoutPotentialAbilityStarRange")),
        "value": values.text((raw.get("TransferValueRange") or {}).get("TransferValueRangeString")),
        "contract_until": values.date(raw.get("FullContract.EndDate")),
    }


def _candidate(raw: dict[str, Any], budget: int | None) -> dict[str, Any]:
    fee = (raw.get("TransferValueRange") or {}).get("TransferValueRangeMaxValue")
    return {
        **_identity(raw),
        # The game counts both in pounds, whatever currency it shows.
        "within_transfer_budget": fee <= budget if fee and fee > 0 and budget is not None else None,
        "pounds": fee if fee and fee > 0 else None,
        "positions_played": values.positions(raw.get("PositionCombinedString")),
        "attributes": {
            item["attribute_id"]: item["value"] for path in condition.ATTRIBUTE_PATHS
            for item in map(condition.attribute, raw.get(path) or [])},
    }


def _public(player: dict[str, Any]) -> dict[str, Any]:
    return {field: value for field, value in player.items() if field not in ("attributes", "positions_played", "pounds")}


def _attributes_met(player: dict[str, Any], profiled: dict[str, Any] | None) -> dict[str, Any]:
    """How many key attributes reach the search profile's lowest value. Where the scouts only know a range, its middle counts."""
    keys = [item for item in (profiled or {}).get("attributes", []) if item["importance"] == "key" and item["floor"]]
    known = [(item, value) for item in keys if (value := middle(player["attributes"].get(item["attribute_id"]))) is not None]
    if not keys or len(known) < len(keys):
        return {"key_attributes_met": None, "key_attributes": len(keys) or None, "below": []}
    below = [item["name"] for item, value in known if value < item["floor"]]
    return {"key_attributes_met": len(keys) - len(below), "key_attributes": len(keys), "below": below}


def middle(value: int | str | None) -> float | None:
    """An attribute as a number. Where the scouts only know a range, its middle."""
    if isinstance(value, str):
        low, _, high = value.partition("-")
        return (int(low) + int(high)) / 2 if low.isdigit() and high.isdigit() else None
    return value


def _mean(row: dict[str, Any]) -> float | None:
    ranges = [row["stars_in_possession"], row["stars_out_of_possession"]]
    return None if None in ranges else round(sum(map(sum, ranges)) / 4, 2)


def _base(place: str | None) -> str | None:
    return place.split(" ")[0] if place else None


def _left_open(rows: list[dict[str, Any]]) -> dict[str, Any]:
    # Someone without a club leaves the club's name open; that is an answer.
    names = sorted({name for row in rows for name in open_properties(row)} - {"Club.Name"})
    return {"unanswered": names} if names else {}
