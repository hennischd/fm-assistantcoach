"""The club around the team: money, transfer clauses, board and facilities."""

import math
import re
from statistics import median
from typing import Any

from .bridge import Bridge, BridgeError
from .game import open_properties
from .values import amounts, date, rating, text

_CLUB = [("root", "Human"), ("base", "Club"), ("contexts", True)]
_AMOUNTS = {
    "balance": "OverallBalance", "transfer_budget": "TransferBudget", "transfer_spending_this_season": "TransferExpenditureThisSeason",
    "wage_budget_per_week": "WageBudget", "wages_per_week": "CurrentWageSpending", "wages_committed_per_week": "CommittedWageSpending",
    "wage_budget_left_per_week": "RemainingWageBudget",
}
_LINES = {"income_this_season": "Income", "expenditure_this_season": "Expenditure"}
_SEASONS = ("ProjectionEndOfSeasonOne", "ProjectionEndOfSeasonTwo", "ProjectionEndOfSeasonThree")
_BOARD = {
    "overall": "BoardConfidenceOverallString", "vision": "BoardVisionString", "matches": "BoardMatchString",
    "squad": "BoardSquadConfidenceString", "tactics": "BoardTacticsString",
    "transfers": "BoardTransferConfidenceOverallSummaryText", "supporters": "SupporterConfidenceOverallString",
}
# How many weeks' wages the game shows, depending on the user's setting
_WEEKS = {"week": 1, "month": 52 / 12, "year": 52}
# How far the rate from the wages may be from the one from the rounded values, as a logarithm: a good fifth
_ROUNDING = 0.2
_GOALS = {"this_season": "VisionObjectiveThisYearObjective", "last_year_of_the_plan": "VisionObjectiveFinalYearObjective"}


def finances(bridge: Bridge) -> dict[str, Any]:
    allowed = ["CanViewFinancesReport", "CanViewRecruitmentBudgets"]
    # The totals named TotalDebt and NetDebt don't match the debts the game lists, so they're left alone.
    raw, unanswered = _read(bridge, _CLUB, [
        *allowed, *_AMOUNTS.values(), "WagesData", *(f"Total{kind}ThisSeason" for kind in _LINES.values()),
        *(f"{kind}BreakdownThisSeason" for kind in _LINES.values()), "ProjectionBalance", "ProjectionTransferBudget", "DebtsAndLoansData"])
    wages = raw.get("WagesData") or {}
    currency, rate, period = _currency(bridge, raw, wages)

    def money(pounds: Any) -> int | None:
        return None if pounds is None else round(pounds * rate)

    result: dict[str, Any] = {"currency": currency, "wage_texts_are_per": period} | {field: money(raw.get(path)) for field, path in _AMOUNTS.items()}
    for field, kind in _LINES.items():
        lines = [line for line in raw.get(f"{kind}BreakdownThisSeason") or [] if line.get("PropertyValue")]
        result[field] = {"total": money(raw.get(f"Total{kind}ThisSeason")), "lines": {
            line.get("Name"): money(line["PropertyValue"]) for line in sorted(lines, key=lambda line: -line["PropertyValue"])}}
    result["wages_by_squad_status"] = [
        {"status": group.get("Name"), "players": group["Quantity"], "average": group.get("AverageBasicWage"),
         "highest": group.get("HighestBasicWage"), "advised_maximum": group.get("AdvisedMaxBasicWage"), "too_high": group.get("IsOverWages")}
        for group in wages.get("PlayerTypeWageData") or [] if group.get("Quantity") and group.get("TotalBasicWageValue") != 0]
    result["projections"] = {field: {
        point["ThisSeason"]: money(point.get("PropertyValue"))
        for season in _SEASONS if (point := (raw.get(path) or {}).get(season))
    } for field, path in (("balance", "ProjectionBalance"), ("transfer_budget", "ProjectionTransferBudget"))}
    # The last row sums up the others and has no dates.
    result["debts"] = [
        {"kind": debt.get("Title"), "borrowed": debt.get("OriginalDebt"), "left": debt.get("RemainingDebt"),
         "per_month": debt.get("PayablePerMonth"), "interest": debt.get("Interest"), "ends": date(debt.get("EndDate"))}
        for debt in raw.get("DebtsAndLoansData") or [] if debt.get("HasEndDate") or debt.get("HasStartDate")]
    hidden = [name for name in allowed if raw.get(name) is False]
    return result | ({"not_shown_to_the_manager": hidden} if hidden else {}) | unanswered


def transfer_budget(bridge: Bridge) -> tuple[int | None, str, float]:
    """The budget in the user's currency, that currency, and what a pound is worth in it."""
    raw, _ = _read(bridge, _CLUB, ["TransferBudget", "WageBudget", "CommittedWageSpending", "WagesData"])
    currency, rate, _ = _currency(bridge, raw, raw.get("WagesData") or {})
    pounds = raw.get("TransferBudget")
    return None if pounds is None else round(pounds * rate), currency, rate


def transfer_clauses(bridge: Bridge) -> dict[str, Any]:
    """Clauses and instalments of past transfers and loans."""
    answer = bridge.get("/get", [
        ("root", "Human"), ("list", "Club.TransferClauses.TransferClausesAll"), ("contexts", True),
        ("props", "Person.UniqueId,Person.Name,TransferPersonClauses")])
    clauses = [
        {"player_id": item["values"].get("Person.UniqueId"), "player": item["values"].get("Person.Name"),
         "kind": clause.get("ClauseDescriptionTitle"), "value": text(clause.get("ClauseValueString")),
         "details": text(clause.get("ClauseDescriptionString")), "progress": text(clause.get("ClauseProgressString")),
         # The other way round the user's club has sold or loaned out the player.
         "user_is_buyer": clause.get("HumanIsBuying"),
         "payments_left": clause.get("ClauseNumberPaymentsLeft") or None, "months_left": clause.get("ClauseNumberMonthsLeft") or None,
         "expires": date(clause.get("ExpiryDate"))}
        for item in answer["items"] for clause in item["values"].get("TransferPersonClauses") or []]
    # The game holds some of them twice.
    clauses = [clause for index, clause in enumerate(clauses) if clause not in clauses[:index]]
    unanswered = sorted({name for item in answer["items"] for name in open_properties(item)})
    return {"count": len(clauses), "clauses": clauses} | ({"unanswered": unanswered} if unanswered else {})


def board(bridge: Bridge) -> dict[str, Any]:
    """What the board and the supporters think, and what the club wants to reach."""
    team = [("root", "Human"), ("base", "Team"), ("contexts", True)]
    opinions, open_opinions = _read(bridge, team, [f"TeamConfidence.{path}" for path in _BOARD.values()])
    goals, open_goals = _read(bridge, [*_CLUB, ("ctx", "VisionIsUsingPerformanceData:false")], [
        "CanViewClubVision", "BoardCulture", *(f"{path}.VisionObjectiveName" for path in _GOALS.values())])
    promises = bridge.get("/get", [
        ("root", "Human"), ("list", "HumanBoardPromises"), ("contexts", True),
        ("props", "InteractionPromiseTitle,InteractionPromiseStatusText,EndDate")])["items"]
    unanswered = [*open_opinions.get("unanswered", []), *open_goals.get("unanswered", [])]
    return {
        "opinions": {field: text(opinions.get(f"TeamConfidence.{path}")) for field, path in _BOARD.items()},
        "goals": {field: text(goals.get(f"{path}.VisionObjectiveName")) for field, path in _GOALS.items()},
        "club_culture": [line for line in (goals.get("BoardCulture") or "").splitlines() if line],
        "promises_to_the_board": [
            {"title": text(row["values"].get("InteractionPromiseTitle")), "status": text(row["values"].get("InteractionPromiseStatusText")),
             "ends": date(row["values"].get("EndDate"))} for row in promises],
    } | ({"unanswered": unanswered} if unanswered else {})


def facilities(bridge: Bridge) -> dict[str, Any]:
    club, open_club = _read(bridge, _CLUB, [
        "CanViewFacilities", *(f"{kind}FacilityRating.Description" for kind in ("Training", "Youth", "Corporate")),
        "StaffInChargeOfNewgens.Name"])
    ground, open_ground = _read(bridge, [("root", "Human"), ("base", "Team"), ("contexts", True)], [
        "Stadium.Name", "Stadium.TotalCapacity", "Stadium.YearBuilt", "TrainingGround.Name"])
    teams = bridge.get("/get", [("root", "Human"), ("list", "Club.Teams"), ("contexts", True), ("props", "Name,UniqueId")])["items"]
    works = bridge.get("/get", [
        ("root", "Human"), ("list", "Team.PlannedStadiumWorks"), ("contexts", True), ("props", "Description")])["items"]
    unanswered = [*open_club.get("unanswered", []), *open_ground.get("unanswered", [])]
    return {
        "training": text(club.get("TrainingFacilityRating.Description")), "youth": text(club.get("YouthFacilityRating.Description")),
        "corporate": text(club.get("CorporateFacilityRating.Description")), "in_charge_of_youth_intake": club.get("StaffInChargeOfNewgens.Name"),
        "stadium": {"name": ground.get("Stadium.Name"), "capacity": ground.get("Stadium.TotalCapacity"), "built": ground.get("Stadium.YearBuilt"),
                    "planned_works": [text(row["values"].get("Description")) for row in works]},
        "training_ground": ground.get("TrainingGround.Name"),
        "teams": [{"id": row["values"].get("UniqueId"), "name": row["values"].get("Name")} for row in teams],
    } | ({"unanswered": unanswered} if unanswered else {})


def other_team(bridge: Bridge, team: str) -> dict[str, Any]:
    """The squad of the club's second or youth team."""
    teams = [row["values"].get("Name") or "" for row in bridge.get("/get", [
        ("root", "Human"), ("list", "Club.Teams"), ("contexts", True), ("props", "Name,UniqueId")])["items"]]
    wanted = team.strip().casefold()
    found = [index for index, name in enumerate(teams) if name.casefold() == wanted] or [
        index for index, name in enumerate(teams) if wanted and wanted in name.casefold()]
    if len(found) != 1:
        raise BridgeError(f"No single team of the club is called {team!r}. There are: {', '.join(teams)}.")
    rows = bridge.get("/get", [("root", "Human"), ("list", f"Club.Teams[{found[0]}].Players"), ("contexts", True), (
        "props", "UniqueId,Name,Age,PositionCombinedString,AverageRating")])["items"]
    return {"team": teams[found[0]], "players": [
        {"id": raw.get("UniqueId"), "name": raw.get("Name"), "age": raw.get("Age"), "positions": raw.get("PositionCombinedString"),
         "average_rating": rating(raw.get("AverageRating"))} for raw in (row["values"] for row in rows)]}


def _read(bridge: Bridge, record: list[tuple[str, Any]], paths: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """One record's values, asked twice if the game leaves some open: it builds a screen's data on the first read."""
    query = [*record, ("props", ",".join(paths))]
    answer = bridge.get("/get", query)
    if open_properties(answer):
        answer = bridge.get("/get", query)
    missing = open_properties(answer)
    return answer["values"], {"unanswered": missing} if missing else {}


def _currency(bridge: Bridge, raw: dict[str, Any], wages: dict[str, Any]) -> tuple[str, float, str | None]:
    """The user's currency, what a pound is worth in it, and the period the game shows wages for.

    The game counts in pounds, and wages per week. The wages screen has an amount in the user's currency, in full, but per week,
    month or year as set in the game. Which one it is shows next to the squad's values, which have no period but are rounded."""
    for path, shown in (("WageBudget", "CurrentWageBudgetValue"), ("CommittedWageSpending", "CommittedWageTotalValue")):
        # Without a period after the amount, as in "/W." or "p/w"
        amount = re.sub(r"\s*(\bp)?/.*", "", wages.get(shown) or "")
        whole = re.fullmatch(r"\D*\d{1,3}([.,'\s]?\d{3})*\D*", amount)
        if not raw.get(path) or not whole:
            continue
        rate, rough = int(re.sub(r"\D", "", amount)) / raw[path], _rate_of_values(bridge)
        if not rate or not rough:
            break
        period, weeks = min(_WEEKS.items(), key=lambda item: abs(math.log(rate / item[1] / rough)))
        # Anything else is an amount cut short or a text read wrong. Pounds are right then, a guessed rate isn't.
        if abs(math.log(rate / weeks / rough)) < _ROUNDING:
            return re.sub(r"[\d.,'\s]", "", amount), rate / weeks, period
    return "£", 1.0, None


def _rate_of_values(bridge: Bridge) -> float | None:
    """Roughly what a pound is worth in the user's currency, from the players' values: the game gives them in both."""
    query = [("root", "Human"), ("list", "Team.Players"), ("contexts", True), ("props", "TransferValueRange")]
    rows = bridge.get("/get", query)["items"]
    # As in _read, the first answer can still be empty.
    if any(open_properties(row) for row in rows):
        rows = bridge.get("/get", query)["items"]
    rates = []
    for row in rows:
        value = row["values"].get("TransferValueRange") or {}
        pounds, shown = value.get("TransferValueRangeMaxValue"), amounts(value.get("TransferValueRangeString"))
        if pounds and pounds > 0 and shown and shown[-1]:
            rates.append(shown[-1] / pounds)
    return median(rates) if rates else None
