"""Contracts, value and record of the user's players, and of those out on loan."""

from typing import Any

from .bridge import Bridge, BridgeError
from .game import open_properties
from .matches import number
from .values import date, position, rating, shown, text

_PLAYERS = "Team.Players"
_CONTRACT = "FullContract."
_WAGE_CHANGES = {
    "each_year": "YearlyWageIncrease", "after_promotion": "PromotionWageIncrease", "after_relegation": "RelegationWageDecrease",
}
_LISTS = {"bonuses": "ContractBonuses.List", "clauses": "ContractClauses.List"}
_LOAN = ["LoanContract.IsValid", "LoanContract.EndDate", "LoanContract.LoanClubWageContribution", "LoanContract.LoanPlayingMonthlyFee",
         "LoanContract.LoanOptions.List"]


def contracts(bridge: Bridge) -> dict[str, Any]:
    paths = [
        "UniqueId", "Name", *(_CONTRACT + path for path in (
            "StartDate", "EndDate", "Wage", *_WAGE_CHANGES.values(), *_LISTS.values(), "AgreedPlayingTime", "FutureAgreedPlayingTime")),
        "TransferValueRange", "TransferStatusDetails", "ActiveInterestedClubsCount", "ActiveTransferOffersCount", "HomeGrownStatusText",
        "CallUpExpectations", *_LOAN]
    answer = bridge.get("/get", [("root", "Human"), ("list", _PLAYERS), ("contexts", True), ("props", ",".join(paths))])
    players = []
    for raw in (item["values"] for item in answer["items"]):
        changes = {field: shown(raw.get(_CONTRACT + path)) for field, path in _WAGE_CHANGES.items()}
        players.append({
            "id": raw.get("UniqueId"),
            "name": raw.get("Name"),
            **terms(raw),
            "wage_changes": {field: change for field, change in changes.items() if change},
            **{field: _add_ons(raw.get(_CONTRACT + path)) for field, path in _LISTS.items()},
            "international_call_up": shown(raw.get("CallUpExpectations")),
            "loan": loan(raw),
        })
    unanswered = sorted({name for item in answer["items"] for name in open_properties(item)})
    return {"count": len(players), "players": players} | ({"unanswered": unanswered} if unanswered else {})


def terms(raw: dict[str, Any]) -> dict[str, Any]:
    """Contract, value and what other clubs want, from one player's raw values."""
    return {
        "contract_from": date(raw.get(_CONTRACT + "StartDate")),
        "contract_until": date(raw.get(_CONTRACT + "EndDate")),
        "wage": shown(raw.get(_CONTRACT + "Wage")),
        "agreed_playing_time": shown(raw.get(_CONTRACT + "AgreedPlayingTime")),
        "future_agreed_playing_time": shown(raw.get(_CONTRACT + "FutureAgreedPlayingTime")),
        "value": text((raw.get("TransferValueRange") or {}).get("TransferValueRangeString")),
        "transfer_status": text((((raw.get("TransferStatusDetails") or {}).get("TransferStatusDescription")) or {}).get("Text")),
        "interested_clubs": raw.get("ActiveInterestedClubsCount"),
        "offers": raw.get("ActiveTransferOffersCount"),
        "home_grown": text(raw.get("HomeGrownStatusText")),
    }


def out_on_loan(bridge: Bridge) -> dict[str, Any]:
    paths = ["Name", "LoanClub.Name", "LoanContract.EndDate", "LoanContract.LoanClubWageContribution", "LoanContract.LoanPlayingMonthlyFee",
             "LoanReport.LoanAppearances", "LoanReport.LoanAverageRating"]
    rows = bridge.get("/get", [("root", "Human"), ("list", "Club.PlayersOutOnLoan"), ("contexts", True), ("props", ",".join(paths))])["items"]
    return {"count": len(rows), "players": [
        {"name": raw.get("Name"), "club": raw.get("LoanClub.Name"), "until": date(raw.get("LoanContract.EndDate")),
         "wage_paid_by_loan_club": text(raw.get("LoanContract.LoanClubWageContribution")),
         "monthly_fee": shown(raw.get("LoanContract.LoanPlayingMonthlyFee")),
         "appearances": raw.get("LoanReport.LoanAppearances"), "average_rating": rating(raw.get("LoanReport.LoanAverageRating"))}
        for raw in (row["values"] for row in rows)]}


def record(bridge: Bridge, player_id: int) -> dict[str, Any]:
    """Form, career and interested clubs of a first-team player."""
    everyone = bridge.get("/get", [("root", "Human"), ("list", _PLAYERS), ("contexts", True), ("props", ",".join(
        ["UniqueId", "Name", "TotalCareerAppearances", "TotalCareerGoals", "PlayerNationalTeamAppearances", "LastFiveMatchesForm.LastFiveMatchesRating"]))])
    raw = next((item["values"] for item in everyone["items"] if item["values"].get("UniqueId") == player_id), None)
    if raw is None:
        raise BridgeError(f"No player {player_id} in the first team; fm_get_managed_squad lists the ids (first_team_squad true).")
    form = _rows(bridge, player_id, "Form.PlayerFormFixturesList", [
        "Fixture.FixtureDate", "Fixture.Competition.Name", "MatchRating", "Position", "Goals", "Assists", "MinuteSubOn", "MinuteSubOff"])
    seasons = _rows(bridge, player_id, "CareerStatsPerSeason", [
        "SeasonYear", "Team.Name", "Division.Name", "Appearances", "Goals", "Assists", "CleanSheets"])
    clubs = _rows(bridge, player_id, "HistorySummaryByTeam", ["Team.Name", "Appearances", "Goals"])
    interest = _rows(bridge, player_id, "ActiveTransferOffersAndAllInterestsList", [
        "Club.Name", "Date", "TotalTransferCost", "TransferInterestTypeString", "TransferOfferType"])
    return {
        "id": player_id,
        "name": raw.get("Name"),
        "last_five_average": rating(raw.get("LastFiveMatchesForm.LastFiveMatchesRating")),
        "matches": [{
            "date": one.get("Fixture.FixtureDate"), "competition": one.get("Fixture.Competition.Name"), "rating": rating(one.get("MatchRating")),
            "position": position(one.get("Position")), "goals": one.get("Goals"), "assists": one.get("Assists"),
            "on_in_minute": one.get("MinuteSubOn") or None, "off_in_minute": one.get("MinuteSubOff") or None} for one in form],
        "career": {
            "appearances": raw.get("TotalCareerAppearances"), "goals": raw.get("TotalCareerGoals"),
            "international_appearances": raw.get("PlayerNationalTeamAppearances")},
        "seasons": [{
            "season": one.get("SeasonYear"), "team": one.get("Team.Name"), "league": one.get("Division.Name"),
            **{field: count(one.get(path)) for field, path in (
                ("appearances", "Appearances"), ("goals", "Goals"), ("assists", "Assists"), ("clean_sheets", "CleanSheets"))}} for one in seasons],
        "clubs": [{
            "team": one.get("Team.Name"), "appearances": count(one.get("Appearances")), "goals": count(one.get("Goals"))} for one in clubs],
        "interest": [{
            "club": one.get("Club.Name"), "kind": text(one.get("TransferInterestTypeString")), "type": text(one.get("TransferOfferType")),
            "date": text(one.get("Date")), "fee": text(one.get("TotalTransferCost"))} for one in interest],
    }


def season(bridge: Bridge) -> dict[str, Any]:
    """The first team's numbers in this season's competitive matches."""
    fields = {"appearances": "Appearances", "goals": "Goals", "assists": "Assists"}
    counted = {"minutes": "Minutes", "xg": "ExpectedGoals", "xa": "ExpectedAssists"}
    rows = bridge.get("/get", [("root", "Human"), ("list", _PLAYERS), ("contexts", True), ("props", ",".join([
        "UniqueId", "Name", *fields.values(), *counted.values(), "AverageRating", "SeasonStatsCombinedRow.YellowCards"]))])["items"]
    return {"players": [{
        "id": raw.get("UniqueId"), "name": raw.get("Name"), **{field: raw.get(path) for field, path in fields.items()},
        **{field: number((raw.get(path) or {}).get("PropertyValue")) for field, path in counted.items()},
        "yellow_cards": raw.get("SeasonStatsCombinedRow.YellowCards"), "average_rating": rating(raw.get("AverageRating")),
    } for raw in (row["values"] for row in rows)]}


def _rows(bridge: Bridge, player_id: int, name: str, paths: list[str]) -> list[dict[str, Any]]:
    return [item["values"] for item in bridge.get("/get", [
        ("root", "Human"), ("list", f"{_PLAYERS}[UniqueId={player_id}].{name}"), ("contexts", True), ("props", ",".join(paths))])["items"]]


def _add_ons(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    return [{"name": text(item.get("AddOnNameString")), "value": text(item.get("AddOnValueString"))} for item in items or [] if not item.get("IsDisabled")]


def loan(raw: dict[str, Any]) -> dict[str, Any] | None:
    # Without a loan the game still answers with empty options.
    if not raw.get("LoanContract.IsValid"):
        return None
    return {
        "until": date(raw.get("LoanContract.EndDate")), "wage_paid_by_loan_club": text(raw.get("LoanContract.LoanClubWageContribution")),
        "monthly_fee": shown(raw.get("LoanContract.LoanPlayingMonthlyFee")), "options": _add_ons(raw.get("LoanContract.LoanOptions.List"))}


def count(value: Any) -> int | None:
    """Numbers here come as such, as text, or as a dash."""
    return int(value) if isinstance(value, int | float) or (isinstance(value, str) and value.isdigit()) else None
