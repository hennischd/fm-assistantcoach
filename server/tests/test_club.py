"""Club, contracts and league against answers in the shape the game gave on 2026-12-22."""

import pytest

from cotrainer import club, league, player, tactics
from cotrainer.bridge import BridgeError
from cotrainer.values import date, shown

STAGE_IDS = {"UIRecordID": 17, "#1835955060": 0, "#1935831924": -1, "#1936946036": -1, "Year": 0}
FEATURES = {
    "Club": {
        "CanViewFinancesReport": True, "CanViewRecruitmentBudgets": False, "OverallBalance": 12253369, "WageBudget": 743818,
        "CommittedWageSpending": 706518, "TotalIncomeThisSeason": 1000,
        "WagesData": {"CurrentWageBudgetValue": "865.879 €", "CommittedWageTotalValue": "822.458 €", "PlayerTypeWageData": [
            {"Name": "Starspieler", "Quantity": 1, "AverageBasicWage": "58K €"}, {"Name": "Niemand", "Quantity": 0}]},
        "IncomeBreakdownThisSeason": [
            {"Name": "Kartenverkauf", "PropertyValue": 100}, {"Name": "Dauerkarten", "PropertyValue": 900}, {"Name": "TV", "PropertyValue": 0}],
        "ProjectionBalance": {"ProjectionEndOfSeasonOne": {"ThisSeason": "2026/27", "PropertyValue": 1000}},
        "DebtsAndLoansData": [
            {"Title": "Sonstige", "RemainingDebt": "12,29Mio. €", "EndDate": "2030-06-30", "HasEndDate": True, "HasStartDate": True},
            {"Title": "Alle", "RemainingDebt": "12,29Mio. €", "EndDate": "1900-01-01", "HasEndDate": False, "HasStartDate": False}],
        "BoardCulture": "Nachwuchs fördern\nDeutsche Spieler verpflichten",
        "VisionObjectiveThisYearObjective.VisionObjectiveName": "In der Bundesliga etablieren",
        "TrainingFacilityRating.Description": "Großartig (7/10)"},
    "Team": {"TeamConfidence.BoardConfidenceOverallString": "Herzlich willkommen.", "Stadium.TotalCapacity": 50000},
    "Team.NextFixture": {"FixtureDate": "2026-08-22", "MatchRules.SubstituteString": ["Maximal 5"]},
    "Team.Tactic.SetPiece": {"PrimaryPenaltyTaker.Name": "Waldschmidt"},
    "Team.Division.Stage": {"IsLeagueStage": True},
    None: {"NumberUnreadMessages": 1},
}
ADD_ON = {"AddOnNameString": "Auflaufprämie", "AddOnValueString": "7K €", "IsDisabled": False}
LISTS = {
    "Club.TransferClauses.TransferClausesAll": [{"Person.UniqueId": 9, "Person.Name": "Bülter", "TransferPersonClauses": [
        {"ClauseDescriptionTitle": "Ratenzahlungen", "ClauseValueString": "46,5K € (jährlich)", "ClauseNumberPaymentsLeft": 3,
         "ExpiryDate": "1900-01-01", "HumanIsBuying": False}]}],
    "HumanBoardPromises": [],
    "Club.Teams": [{"Name": "Köln", "UniqueId": 916}],
    "Team.PlannedStadiumWorks": [],
    "Team.Players": [
        {"UniqueId": 1, "Name": "Schwäbe", "FullContract.EndDate": "2027-06-30", "FullContract.Wage": {"DisplayValue": "34,5K €/W."},
         "FullContract.RelegationWageDecrease": {"DisplayValue": "35%"}, "FullContract.YearlyWageIncrease": {"DisplayValue": "-"},
         "FullContract.ContractBonuses.List": [ADD_ON, ADD_ON | {"IsDisabled": True}], "LoanContract.IsValid": False,
         "LoanContract.LoanOptions.List": [ADD_ON], "CallUpExpectations": {"DisplayValue": {"Text": "–", "Hint": "Nein"}},
         "TransferValueRange": {"TransferValueRangeString": "5,8Mio. € - 7Mio. €", "TransferValueRangeMaxValue": 6013000}},
        {"UniqueId": 2, "Name": "Dallinga", "LoanContract.IsValid": True, "LoanContract.LoanOptions.List": [ADD_ON]}],
    "Club.PlayersOutOnLoan": [{"Name": "Mausehund", "LoanReport.LoanAverageRating": 7.25}],
    "Team.Players[UniqueId=1].Form.PlayerFormFixturesList": [{"MatchRating": 7.3, "Position": 1, "MinuteSubOn": 0}],
    "Team.Players[UniqueId=1].CareerStatsPerSeason": [{"SeasonYear": "25-26", "Appearances": 34, "Goals": 0, "Assists": "-"}],
    "Team.Players[UniqueId=1].HistorySummaryByTeam": [{"Team.Name": "Köln", "Appearances": 147, "Goals": "3"}],
    "Team.Players[UniqueId=1].ActiveTransferOffersAndAllInterestsList": [{"Club.Name": "Hull", "Date": "-"}],
    "Team.Division.CurrentLiveTableStages": [
        {"RowData.Name": "Ligaspiele", "RowData.Stage": {"$ref": "CompetitionStage", "ids": STAGE_IDS}}],
    "Team.Division.Stage.LeagueTable": [{"Team.Name": "B", "TablePosition": 2}, {"Team.Name": "A", "TablePosition": 1}],
    "Team.Division.TeamList": [{"Name": "1. FC Köln"}, {"Name": "Union Berlin"}, {"Name": "Bayern"}, {"Name": "Bayer 04"}],
    "Team.Division.TeamList[1].Players": [
        {"Name": "Raab", "TransferValueRange": {"TransferValueRangeString": "-", "ScoutingKnowledgeLevel": {"Text": "Umfassend"}}}],
    "GeneralCalendar.DaysOverview": [{"Date": "2026-08-17", "Events": [{"Title": "Training"}]}],
    "Team.Next5FixturesData": [{"Fixture.HomeTeam.Name": "Osnabrück"}],
    "Team.SquadSelectionRules": [{"SquadSelectionRuleString": "Mindestens 8"}],
    "Club.PlayersExpectingToBeCalledUp": [{"Name": "Mensah"}],
    "HumanPortalUnreadMessages": [{"NewsTitleString": "<b>Angebot</b>"}],
    "Team.Tactic.SetPiece.SetPiecePenaltyTakersList": [{"Index": 1, "Player.Name": "Jóhannesson"}, {"Index": 0, "Player.Name": "Waldschmidt"}],
}


@pytest.fixture
def career(fake):
    bridge, answers, requests = fake

    def get(q):
        if "list" in q:
            return 200, {"items": [{"source": {}, "values": values} for values in LISTS[q["list"][0]]]}
        return 200, {"values": FEATURES[q.get("base", [None])[0]]}

    answers["/get"] = get
    return bridge, requests


def test_finances_in_the_users_currency(career):
    result = club.finances(career[0])
    assert (result["currency"], result["wage_budget_per_week"], result["wages_committed_per_week"]) == ("€", 865879, 822458)
    assert result["balance"] == round(12253369 * 865879 / 743818)
    assert list(result["income_this_season"]["lines"]) == ["Dauerkarten", "Kartenverkauf"]
    assert [group["status"] for group in result["wages_by_squad_status"]] == ["Starspieler"]
    assert [debt["kind"] for debt in result["debts"]] == ["Sonstige"]
    assert result["projections"]["balance"] == {"2026/27": round(1000 * 865879 / 743818)}
    assert result["not_shown_to_the_manager"] == ["CanViewRecruitmentBudgets"]


@pytest.mark.parametrize(("shown_amount", "value", "expected"), [
    ("£743,818", "£1M", ("£", 1, "week")), ("1 487 636 kr", "2M", ("kr", 2, "week")), ("1.487.636 €", "1,5M € - 2,1Mio. €", ("€", 2, "week")),
    # Wages shown per month or year don't make the pound worth more.
    ("6.446.423 €", "2Mio. €", ("€", 2, "month")), ("77.357.072 €", "2Mio. €", ("€", 2, "year")), ("£38,678,536 p/a", "£1M", ("£", 1, "year")),
    # A currency worth far less than the pound isn't taken for a longer period.
    ("148.763.600 ¥", "200M", ("¥", 200, "week")),
    # Shortened amounts would give a wrong rate, and without a value the period isn't known.
    ("875K €", "1,2Mio. €", ("£", 1, None)), ("1,49Mio. €", "2Mio. €", ("£", 1, None)), ("", "2Mio. €", ("£", 1, None)),
    ("1.487.636 €", "-", ("£", 1, None))])
def test_currency_from_the_wages_screen(fake, shown_amount, value, expected):
    bridge, answers, _ = fake
    answers["/get"] = lambda q: (200, {"items": [{"values": {"TransferValueRange": {
        "TransferValueRangeString": value, "TransferValueRangeMaxValue": 1_000_000}}}, {"values": {}}]})
    currency, rate, period = club._currency(bridge, {"WageBudget": 743818}, {"CurrentWageBudgetValue": shown_amount})
    assert (currency, pytest.approx(rate), period) == expected


def test_wages_per_year_leave_the_budgets_alone(career, monkeypatch):
    wages = FEATURES["Club"]["WagesData"] | {"CurrentWageBudgetValue": "45.025.708 €"}
    monkeypatch.setitem(FEATURES, "Club", FEATURES["Club"] | {"WagesData": wages, "TransferBudget": 48_000_000, "RemainingWageBudget": 132_000})
    rate = 865879 / 743818
    result = club.finances(career[0])
    assert (result["transfer_budget"], result["wage_budget_per_week"], result["wage_texts_are_per"]) == (round(48_000_000 * rate), 865_879, "year")
    assert result["wage_budget_left_per_week"] == round(132_000 * rate)
    assert club.transfer_budget(career[0])[:2] == (round(48_000_000 * rate), "€")


def test_club(career):
    bridge, _ = career
    clause = club.transfer_clauses(bridge)["clauses"][0]
    assert (clause["player"], clause["payments_left"], clause["expires"], clause["user_is_buyer"]) == ("Bülter", 3, None, False)
    view = club.board(bridge)
    assert view["goals"]["this_season"] == "In der Bundesliga etablieren"
    assert (view["opinions"]["overall"], len(view["club_culture"])) == ("Herzlich willkommen.", 2)
    assert club.facilities(bridge)["stadium"]["capacity"] == 50000


def test_contracts(career):
    bridge, _ = career
    own, borrowed = player.contracts(bridge)["players"]
    assert (own["contract_until"], own["wage"], own["wage_changes"]) == ("2027-06-30", "34,5K €/W.", {"after_relegation": "35%"})
    assert own["bonuses"] == [{"name": "Auflaufprämie", "value": "7K €"}]
    assert (own["loan"], own["international_call_up"], own["value"]) == (None, None, "5,8Mio. € - 7Mio. €")
    assert borrowed["loan"]["options"]
    assert player.out_on_loan(bridge)["players"][0]["average_rating"] == 7.25


def test_player_record(career):
    bridge, _ = career
    result = player.record(bridge, 1)
    assert (result["matches"][0]["position"], result["matches"][0]["on_in_minute"]) == ("GK", None)
    assert (result["seasons"][0]["goals"], result["seasons"][0]["assists"], result["clubs"][0]["goals"]) == (0, None, 3)
    assert result["interest"][0]["club"] == "Hull"
    with pytest.raises(BridgeError, match="No player 5"):
        player.record(bridge, 5)


def test_league(career):
    bridge, requests = career
    assert [team["team"] for team in league.table(bridge)["table"]] == ["A", "B"]
    assert {"MainStageIndex:0", "SubStageIndex:-1", "SubSubStageIndex:-1", "Year:0"} <= set(requests[-1][1]["ctx"])
    assert league.rival_squad(bridge, "union")["players"][0]["scouting_knowledge"] == "Umfassend"
    # Another club's team must never be passed to the game as the team in question.
    assert {ref for _, query in requests[-2:] for ref in query.get("ref", [])} == {"team:Team"}
    for name, message in (("bay", "Several clubs"), ("Schalke", "No club"), (" ", "No club")):
        with pytest.raises(BridgeError, match=message):
            league.rival_squad(bridge, name)
    ahead = league.upcoming(bridge)
    assert (ahead["week"][0]["events"], ahead["next_match_rules"]["substitutes"]) == (["Training"], ["Maximal 5"])
    assert league.unread_messages(bridge)["messages"][0]["title"] == "Angebot"
    assert tactics.penalty_takers(bridge)["order"] == ["Waldschmidt", "Jóhannesson"]


def test_values_without_content():
    assert (date("1900-01-01"), date(None), date("2027-06-30")) == (None, None, "2027-06-30")
    assert (shown(None), shown({"DisplayValue": "-"}), shown({"DisplayValue": {"Text": "Ja"}})) == (None, None, "Ja")
