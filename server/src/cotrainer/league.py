"""The league, the other clubs in it and what lies ahead."""

import re
from typing import Any

from .bridge import Bridge, BridgeError
from .condition import ATTRIBUTE_CONTEXTS, ATTRIBUTES, attribute
from .game import open_properties
from .lineup import middle
from .matches import number
from .values import date, rating, text

_LEAGUE = "Team.Division"
_OF_THE_LEAGUE = [("ctx", "Gender:0"), ("ref", f"Competition:{_LEAGUE}")]
# The game's numbers for the stage of a competition, under the ids its references carry them with.
_STAGE = {"MainStageIndex": "#1835955060", "SubStageIndex": "#1935831924", "SubSubStageIndex": "#1936946036", "Year": "Year"}
_TABLE = {
    "team": "Team.Name", "position": "TablePosition", "played": "LeagueGamesPlayed", "won": "LeagueGamesWon", "drawn": "LeagueGamesDrawn",
    "lost": "LeagueGamesLost", "goals_for": "LeagueGoalsFor", "goals_against": "LeagueGoalsAgainst", "points": "LeaguePoints",
}
TEAMS = f"{_LEAGUE}.TeamList"
_COMPETITIONS = "Team.CurrentComps"
_OPINION = ["ScoutRecommendation", "ScoutCurrentAbilityStarRange", "ScoutPotentialAbilityStarRange"]
_MATCH_NUMBERS = {"goals": "Score", "xg": "ExpectedGoals", "possession": "Possession", "shots": "Shots", "shots_on_target": "ShotsOnTarget"}

# The game's numbers for its player rankings. Each list ends after 100 players.
_LEADERS = {
    "goals": 2, "assists": 5, "average_rating": 27, "xg": 68, "xa": 69, "key_passes": 23, "chances_created": 54, "dribbles": 62,
    "progressive_passes": 126, "tackles_won": 63, "interceptions": 26, "possession_won": 67, "clean_sheets": 20, "saves": 103,
}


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


def leaders(bridge: Bridge, limit: int = 10, stats: list[str] | None = None) -> dict[str, Any]:
    """The best players of the user's league by each statistic, or only by those named, and where the user's own stand."""
    own = bridge.get("/get", [("root", "Human"), ("props", "Team.Name")])["values"].get("Team.Name")
    paths = ["Player.UniqueId", "Player.Name", "Player.Age", "Player.PositionCombinedString", "Team.Name", "StatValueFloat", "Position"]
    rankings = {}
    for stat, kind in ((stat, _LEADERS[stat]) for stat in stats or _LEADERS):
        rows = bridge.get("/get", [
            ("root", "Human"), ("ctx", "Gender:0"), ("ctx", "Stage:-1"), ("ctx", f"Type:{kind}"), ("list", f"{_LEAGUE}.PlayerStats.Players"),
            ("props", ",".join(paths))])["items"]
        ranked, rank = [], None
        for raw in (row["values"] for row in rows):
            # Only the first of several equals carries the number ("1."), the others a "=".
            rank = int(found[0]) if (found := re.findall(r"\d+", raw.get("Position") or "")) else rank
            ranked.append({
                "rank": rank, "id": raw.get("Player.UniqueId"), "name": raw.get("Player.Name"), "age": raw.get("Player.Age"),
                "positions": raw.get("Player.PositionCombinedString"), "team": raw.get("Team.Name"),
                "value": rating(raw.get("StatValueFloat")) if stat == "average_rating" else number(raw.get("StatValueFloat"))})
        rankings[stat] = {"best": ranked[:limit], "own": [one for one in ranked if own and one["team"] == own], "listed": len(ranked)}
    return {"team": own, "rankings": rankings}


def rival_squad(bridge: Bridge, team: str) -> dict[str, Any]:
    """Another club of the user's league as the manager sees it. The team is only a place in the league's list here:
    passing it to the game as the team in question (ref=team:) once turned the manager's own team into it."""
    index, club = _team(bridge, team)
    answer = bridge.get("/get", [
        ("root", "Human"), ("list", f"{TEAMS}[{index}].Players"), ("contexts", True), ("ref", "team:Team"),
        ("props", ",".join(["Name", "Age", "PositionCombinedString", "AverageRating", "TransferValueRange", *_OPINION]))])
    players = []
    for raw in (item["values"] for item in answer["items"]):
        value = raw.get("TransferValueRange") or {}
        players.append({
            "name": raw.get("Name"), "age": raw.get("Age"), "positions": raw.get("PositionCombinedString"),
            "average_rating": rating(raw.get("AverageRating")), "value": text(value.get("TransferValueRangeString")),
            "scouting_knowledge": text((value.get("ScoutingKnowledgeLevel") or {}).get("Text")), **_opinion(raw)})
    unanswered = sorted({name for item in answer["items"] for name in open_properties(item)})
    return {"team": club, "count": len(players), "players": players} | ({"unanswered": unanswered} if unanswered else {})


def upcoming(bridge: Bridge) -> dict[str, Any]:
    """This week, the next matches and the rules that hold for them."""
    days = bridge.get("/get", [
        ("root", "Human"), ("list", "GeneralCalendar.DaysOverview"), ("contexts", True), ("props", "Date,DayOfTheWeek,IsCurrentDay,Events")])["items"]
    fixtures = next_matches(bridge)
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
        "next_matches": fixtures,
        "next_match_rules": {
            "date": rules.get("FixtureDate"), "competition": rules.get("Competition.Name"),
            "substitutes": rules.get("MatchRules.SubstituteString"), "eligibility": rules.get("MatchRules.SquadRegistration")},
        "league_squad_rules": [text(item["values"].get("SquadSelectionRuleString")) for item in squad],
        "expecting_international_call_up": [item["values"].get("Name") for item in called_up],
    }


def next_matches(bridge: Bridge) -> list[dict[str, Any]]:
    """The next five matches."""
    rows = bridge.get("/get", [("root", "Human"), ("list", "Team.Next5FixturesData"), ("contexts", True), ("props", ",".join(
        f"Fixture.{path}" for path in ("FixtureDate", "Competition.Name", "HomeTeam.Name", "AwayTeam.Name")))])["items"]
    return [{
        "date": one.get("Fixture.FixtureDate"), "competition": one.get("Fixture.Competition.Name"),
        "home": one.get("Fixture.HomeTeam.Name"), "away": one.get("Fixture.AwayTeam.Name")} for one in (item["values"] for item in rows)]


def unread_messages(bridge: Bridge) -> dict[str, Any]:
    count = bridge.get("/get", [("root", "Human"), ("contexts", True), ("props", "NumberUnreadMessages")])["values"].get("NumberUnreadMessages")
    rows = bridge.get("/get", [("root", "Human"), ("list", "HumanPortalUnreadMessages"), ("contexts", True), (
        "props", "Date,NewsItemTimeSent,NewsTitleString,NewsPersonSender.Name")])["items"]
    return {"unread": count, "messages": [
        {"date": raw.get("Date"), "time": raw.get("NewsItemTimeSent"), "title": text(raw.get("NewsTitleString")),
         "sender": raw.get("NewsPersonSender.Name")} for raw in (row["values"] for row in rows)]}


def inbox(bridge: Bridge, limit: int = 20, with_text: bool = False) -> dict[str, Any]:
    """The newest messages. Reading titles leaves unread ones unread; whether the text does isn't known, so it is only
    asked for of messages the user has read."""
    query = [("root", "Human"), ("list", "HumanPortalFilteredMessages"), ("ctx", "PortalMessagesTab:0"), ("ctx", "StringType:"), ("contexts", True)]
    answer = bridge.get("/get", [*query, ("take", limit), ("props", "Date,NewsTitleString,NewsPersonSender.Name,NewsItemHasBeenRead")])
    messages = []
    for place, raw in enumerate(row["values"] for row in answer["items"]):
        message = {"date": raw.get("Date"), "title": text(raw.get("NewsTitleString")), "sender": raw.get("NewsPersonSender.Name"),
                   "read": raw.get("NewsItemHasBeenRead")}
        if with_text and message["read"] is True:
            found = bridge.get("/get", [*query, ("skip", place), ("take", 1), ("props", "NewsTitleString,NewsBodyString")])["items"]
            if found and found[0]["values"].get("NewsTitleString") == raw.get("NewsTitleString"):  # no new message came in between
                message["text"] = text(found[0]["values"].get("NewsBodyString"))
        messages.append(message)
    return {"messages": messages}


def rival_player(bridge: Bridge, team: str, name: str) -> dict[str, Any]:
    """One player of another club of the league, with the attributes the scouts know."""
    index, club = _team(bridge, team)
    paths = [path for group, path in ATTRIBUTES.items() if group != "set_pieces"]
    rows = bridge.get("/get", [
        ("root", "Human"), ("list", f"{TEAMS}[{index}].Players"), ("contexts", True), *ATTRIBUTE_CONTEXTS,
        ("props", ",".join(["UniqueId", "Name", "Nation.Name", "FullContract.EndDate", *_OPINION, *paths]))])["items"]
    found = [raw for raw in (row["values"] for row in rows) if name.strip().casefold() in (raw.get("Name") or "").casefold()]
    if len(found) != 1:
        raise BridgeError(f"{len(found)} players of {club} match {name!r}. They have: {', '.join(row['values'].get('Name') or '?' for row in rows)}.")
    raw = found[0]
    return {
        "id": raw.get("UniqueId"), "name": raw.get("Name"), "team": club, "nation": raw.get("Nation.Name"),
        "contract_until": date(raw.get("FullContract.EndDate")), **_opinion(raw),
        "attributes": {group: [attribute(item) for item in raw.get(path) or []] for group, path in ATTRIBUTES.items() if path in paths}}


def rival_matches(bridge: Bridge, team: str) -> dict[str, Any]:
    """The matches of another club of the league, played and next."""
    index, club = _team(bridge, team)
    return {"team": club, "matches": _matches(bridge, index)}


def performance(bridge: Bridge) -> dict[str, Any]:
    """Every club's averages over its league matches of this season."""
    names, league = _names(bridge), league_name(bridge)
    clubs = []
    for index, club in enumerate(names):
        played = [match for match in _matches(bridge, index) if match["played"] and match["competition"] == league]
        sides = [("for", "against") if match["home"] == club else ("against", "for") for match in played]
        averages = {}
        for field in _MATCH_NUMBERS:
            for wanted in ("for", "against"):
                numbers = [match["home_" + field] if side[0] == wanted else match["away_" + field] for match, side in zip(played, sides, strict=True)]
                numbers = [value for value in numbers if value is not None]
                averages[f"{field}_{wanted}"] = round(sum(numbers) / len(numbers), 2) if numbers else None
        clubs.append({"team": club, "matches": len(played), "per_match": averages})
    return {"league": league, "clubs": sorted(clubs, key=lambda club: -((club["per_match"]["xg_for"] or 0) - (club["per_match"]["xg_against"] or 0)))}


def cup(bridge: Bridge) -> dict[str, Any]:
    """The rounds the user's cups are in now, with all ties."""
    league, year = league_name(bridge), _season(bridge)
    competitions = bridge.get("/get", [("root", "Human"), ("list", _COMPETITIONS), ("contexts", True), ("props", "UniqueId,Name")])["items"]
    result = []
    for index, name in enumerate(item["values"].get("Name") for item in competitions):
        if name == league:
            continue
        place = f"{_COMPETITIONS}[{index}]"
        current = {item["values"].get("StageName") for item in bridge.get("/get", [
            ("root", "Human"), ("list", f"{place}.CurrentStages"), ("ctx", "Gender:0"), ("contexts", True), ("props", "StageName")])["items"]}
        result.append({"competition": name, "round": None, "ties": []})
        # The game gives the round's name but not its number, so its rounds are gone through in order.
        for number in range(12) if current else ():
            stage = [
                ("root", "Human"), ("ctx", "Gender:0"), ("ctx", f"MainStageIndex:{number}"), ("ctx", "SubStageIndex:0"),
                ("ctx", "SubSubStageIndex:-1"), ("ctx", f"Year:{year}"), ("ref", f"Competition:{place}")]
            info = bridge.get("/get", [*stage, ("base", f"{place}.Stage"), ("props", "StageName,IsCupStage")])["values"]
            if not info.get("StageName"):
                break
            if info["StageName"] in current and info.get("IsCupStage"):
                ties = bridge.get("/get", [*stage, ("list", f"{place}.Stage.CupTies"), (
                    "props", "HomeTeam.Team.Name,AwayTeam.Team.Name,HomeScore,AwayScore")])["items"]
                result[-1] |= {"round": info["StageName"], "ties": [{
                    "home": raw.get("HomeTeam.Team.Name"), "away": raw.get("AwayTeam.Team.Name"),
                    "home_score": raw.get("HomeScore"), "away_score": raw.get("AwayScore")} for raw in (tie["values"] for tie in ties)]}
                break
    return {"cups": result}


def competitions(bridge: Bridge) -> dict[str, Any]:
    """What the user's team plays in, and the leagues that are playable in this career."""
    def names(path: str) -> list[str]:
        return [item["values"].get("Name") for item in bridge.get("/get", [
            ("root", "Human"), ("list", path), ("ctx", "Gender:0"), ("contexts", True), ("props", "Name")])["items"]]
    nations = "Club.Nation.Continent.PlayableNations"
    return {"own": names(_COMPETITIONS), "playable_leagues": {
        nation: names(f"{nations}[{index}].PlayableLeagues") for index, nation in enumerate(names(nations))}}


def _names(bridge: Bridge) -> list[str]:
    return [item["values"].get("Name") or "" for item in bridge.get("/get", [
        ("root", "Human"), ("list", TEAMS), ("contexts", True), ("props", "UniqueId,Name")])["items"]]


def _team(bridge: Bridge, team: str) -> tuple[int, str]:
    """A club of the league by name or a clear part of it: its place in the league's list, and its name."""
    teams, wanted = _names(bridge), team.strip().casefold()
    found = [index for index, name in enumerate(teams) if name.casefold() == wanted] or [
        index for index, name in enumerate(teams) if wanted and wanted in name.casefold()]
    if len(found) != 1:
        raise BridgeError(f"{'Several clubs match' if found else 'No club in the league is called'} {team!r}. The league has: {', '.join(teams)}.")
    return found[0], teams[found[0]]


def league_name(bridge: Bridge) -> str | None:
    return bridge.get("/get", [("root", "Human"), ("base", _LEAGUE), ("contexts", True), ("props", "Name")])["values"].get("Name")


def _season(bridge: Bridge) -> int:
    """The year the season began in; seasons here change in summer."""
    today = bridge.get("/get", [("root", "game"), ("contexts", True), ("props", "CurrentGameDate")])["values"]["CurrentGameDate"]
    return int(today[:4]) - (int(today[5:7]) < 7)


def _matches(bridge: Bridge, index: int) -> list[dict[str, Any]]:
    paths = ["FixtureDate", "Competition.Name", "Competition.IsFriendly", "HasResult", "HomeTeam.Name", "AwayTeam.Name"]
    numbers = {f"{side.lower()}_{field}": side + path for side in ("Home", "Away") for field, path in _MATCH_NUMBERS.items()}
    rows = bridge.get("/get", [
        ("root", "Human"), ("list", f"{TEAMS}[{index}].FixtureList"), ("ctx", "PreviousAmount:100"), ("ctx", "FutureAmount:3"),
        ("ctx", "FixturePadding:0"), ("ctx", "YearIndex:0"), ("contexts", True), ("props", ",".join([*paths, *numbers.values()]))])["items"]
    return [{
        "date": raw.get("FixtureDate"), "competition": raw.get("Competition.Name"), "friendly": raw.get("Competition.IsFriendly"),
        "played": raw.get("HasResult"), "home": raw.get("HomeTeam.Name"), "away": raw.get("AwayTeam.Name"),
        **({field: number(raw.get(path)) for field, path in numbers.items()} if raw.get("HasResult") else {}),
    } for raw in (row["values"] for row in rows)]


def _opinion(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "recommendation": text(raw.get("ScoutRecommendation")), "stars": middle(raw.get("ScoutCurrentAbilityStarRange")),
        "potential_stars": middle(raw.get("ScoutPotentialAbilityStarRange"))}
