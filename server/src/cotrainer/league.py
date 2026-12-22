"""The league, the other clubs in it and what lies ahead."""

from typing import Any

from .bridge import Bridge, BridgeError
from .game import open_properties
from .values import rating, text

_LEAGUE = "Team.Division"
_OF_THE_LEAGUE = [("ctx", "Gender:0"), ("ref", f"Competition:{_LEAGUE}")]
# The game's numbers for the stage of a competition, under the ids its references carry them with.
_STAGE = {"MainStageIndex": "#1835955060", "SubStageIndex": "#1935831924", "SubSubStageIndex": "#1936946036", "Year": "Year"}
_TABLE = {
    "team": "Team.Name", "position": "TablePosition", "played": "LeagueGamesPlayed", "won": "LeagueGamesWon", "drawn": "LeagueGamesDrawn",
    "lost": "LeagueGamesLost", "goals_for": "LeagueGoalsFor", "goals_against": "LeagueGoalsAgainst", "points": "LeaguePoints",
}
_TEAMS = f"{_LEAGUE}.TeamList"


def table(bridge: Bridge) -> dict[str, Any]:
    """The table of the user's league."""
    stages = bridge.get("/get", [
        ("root", "Human"), ("list", f"{_LEAGUE}.CurrentLiveTableStages"), ("ctx", "Gender:0"), ("props", "RowData.Name,RowData.Stage")])["items"]
    for stage in stages:
        ids = (stage["values"].get("RowData.Stage") or {}).get("ids") or {}
        if any(key not in ids for key in _STAGE.values()):
            continue
        place = [("root", "Human"), *_OF_THE_LEAGUE, *(("ctx", f"{name}:{ids[key]}") for name, key in _STAGE.items())]
        info = bridge.get("/get", [*place, ("base", f"{_LEAGUE}.Stage"), ("props", "StageName,IsLeagueStage,IsCupStage")])["values"]
        if not info.get("IsLeagueStage"):
            continue
        rows = bridge.get("/get", [
            *place, ("ctx", "LeagueTableType:0"), ("list", f"{_LEAGUE}.Stage.LeagueTable"), ("props", ",".join(_TABLE.values()))])["items"]
        teams = [{field: row["values"].get(path) for field, path in _TABLE.items()} for row in rows]
        return {"stage": stage["values"].get("RowData.Name"), "table": sorted(teams, key=lambda team: team["position"] or len(teams))}
    raise BridgeError("The game shows no league table for the user's league at the moment.")


def rival_squad(bridge: Bridge, team: str) -> dict[str, Any]:
    """Another club of the user's league as the manager sees it. The team is only a place in the league's list here:
    passing it to the game as the team in question once turned the manager's own team into it."""
    teams = [item["values"].get("Name") or "" for item in bridge.get("/get", [
        ("root", "Human"), ("list", _TEAMS), ("contexts", True), ("props", "UniqueId,Name")])["items"]]
    wanted = team.strip().casefold()
    found = [index for index, name in enumerate(teams) if name.casefold() == wanted] or [
        index for index, name in enumerate(teams) if wanted and wanted in name.casefold()]
    if len(found) != 1:
        raise BridgeError(f"{'Several clubs match' if found else 'No club in the league is called'} {team!r}. The league has: {', '.join(teams)}.")
    answer = bridge.get("/get", [
        ("root", "Human"), ("list", f"{_TEAMS}[{found[0]}].Players"), ("contexts", True),
        ("props", "Name,Age,PositionCombinedString,AverageRating,TransferValueRange")])
    players = []
    for raw in (item["values"] for item in answer["items"]):
        value = raw.get("TransferValueRange") or {}
        players.append({
            "name": raw.get("Name"), "age": raw.get("Age"), "positions": raw.get("PositionCombinedString"),
            "average_rating": rating(raw.get("AverageRating")), "value": text(value.get("TransferValueRangeString")),
            "scouting_knowledge": text((value.get("ScoutingKnowledgeLevel") or {}).get("Text"))})
    unanswered = sorted({name for item in answer["items"] for name in open_properties(item)})
    return {"team": teams[found[0]], "count": len(players), "players": players} | ({"unanswered": unanswered} if unanswered else {})


def upcoming(bridge: Bridge) -> dict[str, Any]:
    """This week, the next matches and the rules that hold for them."""
    days = bridge.get("/get", [
        ("root", "Human"), ("list", "GeneralCalendar.DaysOverview"), ("contexts", True), ("props", "Date,DayOfTheWeek,IsCurrentDay,Events")])["items"]
    fixtures = bridge.get("/get", [("root", "Human"), ("list", "Team.Next5FixturesData"), ("contexts", True), ("props", ",".join(
        f"Fixture.{path}" for path in ("FixtureDate", "Competition.Name", "HomeTeam.Name", "AwayTeam.Name")))])["items"]
    rules = bridge.get("/get", [("root", "Human"), ("base", "Team.NextFixture"), ("contexts", True), (
        "props", "FixtureDate,Competition.Name,MatchRules.SubstituteString,MatchRules.SquadRegistration")])["values"] if fixtures else {}
    # Whether the squad meets these rules stays open, so only the rules themselves are asked for.
    squad = bridge.get("/get", [
        ("root", "Human"), ("list", "Team.SquadSelectionRules"), ("ref", f"Competition:{_LEAGUE}"), ("contexts", True),
        ("props", "SquadSelectionRuleString")])["items"]
    called_up = bridge.get("/get", [
        ("root", "Human"), ("list", "Club.PlayersExpectingToBeCalledUp"), ("contexts", True), ("props", "Name")])["items"]
    return {
        "week": [{
            "date": day.get("Date"), "today": day.get("IsCurrentDay"),
            "events": [title for event in day.get("Events") or [] if (title := text(event.get("Title")))]} for day in (item["values"] for item in days)],
        "next_matches": [{
            "date": one.get("Fixture.FixtureDate"), "competition": one.get("Fixture.Competition.Name"),
            "home": one.get("Fixture.HomeTeam.Name"), "away": one.get("Fixture.AwayTeam.Name")} for one in (item["values"] for item in fixtures)],
        "next_match_rules": {
            "date": rules.get("FixtureDate"), "competition": rules.get("Competition.Name"),
            "substitutes": rules.get("MatchRules.SubstituteString"), "eligibility": rules.get("MatchRules.SquadRegistration")},
        "league_squad_rules": [text(item["values"].get("SquadSelectionRuleString")) for item in squad],
        "expecting_international_call_up": [item["values"].get("Name") for item in called_up],
    }


def unread_messages(bridge: Bridge) -> dict[str, Any]:
    count = bridge.get("/get", [("root", "Human"), ("contexts", True), ("props", "NumberUnreadMessages")])["values"].get("NumberUnreadMessages")
    rows = bridge.get("/get", [("root", "Human"), ("list", "HumanPortalUnreadMessages"), ("contexts", True), (
        "props", "Date,NewsItemTimeSent,NewsTitleString,NewsPersonSender.Name")])["items"]
    return {"unread": count, "messages": [
        {"date": raw.get("Date"), "time": raw.get("NewsItemTimeSent"), "title": text(raw.get("NewsTitleString")),
         "sender": raw.get("NewsPersonSender.Name")} for raw in (row["values"] for row in rows)]}
