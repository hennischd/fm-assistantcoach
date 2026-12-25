"""The look back at the season, on made-up answers; the game isn't involved."""

import pytest

from cotrainer import game, history, league, matches, player, recap
from cotrainer.bridge import BridgeError


def match(date, goals, against, competition="Liga", opponent="X", **changes):
    return {"match_index": 0, "date": date, "competition": competition, "friendly": False, "venue": "home", "opponent": opponent, "played": True,
            "goals_for": goals, "goals_against": against, "xg_for": 1.5, "xg_against": 1.0} | changes


def team(name, position, played, points=0):
    return {"team": name, "position": position, "played": played, "won": 0, "drawn": 0, "lost": 0, "goals_for": 0, "goals_against": 0, "points": points}


def person(number, **changes):
    return {"id": number, "name": f"P{number}", "age": 20, "on_loan": False, "contract_club": "SC"} | changes


def numbers(number, **changes):
    return {"id": number, "name": f"P{number}", "appearances": 5, "goals": 0, "assists": 0, "minutes": 900, "average_rating": None} | changes


@pytest.fixture
def look(monkeypatch):
    """changes as {player: (since, until, points)}. What is given as an error the game doesn't answer."""
    def run(played=(), upcoming=(), table=(), season=(), squad=(), ranks=None, changes=None, division="Liga", date="2026-12-01T00:00:00"):
        def answer(value):
            def read(*_, **__):
                if isinstance(value, BridgeError):
                    raise value
                return value
            return read

        monkeypatch.setattr(history, "record", answer(None))
        monkeypatch.setattr(game, "status", answer({"club": "SC", "game_date": date, "manager": "Somebody"}))
        monkeypatch.setattr(game, "squad", answer({"players": list(squad)}))
        monkeypatch.setattr(matches, "matches", answer({"team": "SC", "played": list(played), "upcoming": list(upcoming)}))
        monkeypatch.setattr(league, "table", answer(table if isinstance(table, BridgeError) else {"table": list(table)}))
        monkeypatch.setattr(league, "league_name", answer(division))
        monkeypatch.setattr(player, "season", answer(season if isinstance(season, BridgeError) else {"players": list(season)}))
        monkeypatch.setattr(league, "leaders", answer(ranks if isinstance(ranks, BridgeError) else {
            "rankings": {stat: {"own": [{"id": number, "rank": rank} for number, rank in (ranks or {}).get(stat, [])]} for stat in recap.BEST}}))
        monkeypatch.setattr(history, "season_changes", answer({number: {"last_season": None, "this_season": found and dict(
            zip(("since", "until", "change"), found, strict=True))} for number, found in (changes or {}).items()}))
        return recap.recap(None)
    return run


def test_results(look):
    found = look([match("2026-09-12", 1, 1), match("2026-08-20", 4, 0, "Pokal"), match("2026-09-05", 5, 1, opponent="Y"), match("2026-09-19", 0, 2)])
    assert found["record"] == {"played": 4, "won": 2, "drawn": 1, "lost": 1, "goals_for": 10, "goals_against": 4, "xg_for": 1.5, "xg_against": 1.0}
    assert [(one["competition"], one["won"], one["played"]) for one in found["competitions"]] == [("Pokal", 1, 1)]
    # The same margin: more goals count more.
    assert found["biggest_win"]["opponent"] == "Y"
    assert [(one["date"], one["result"], one["points"]) for one in found["course"]] == [
        ("2026-09-05", "won", 3), ("2026-09-12", "drawn", 4), ("2026-09-19", "lost", 4)]


def test_before_the_first_matchday(look):
    found = look(table=[team("SC", 1, 0), team("X", 2, 0)], season=[numbers(1, minutes=0)], squad=[person(1)], date="2026-08-01")
    assert (found["place"], found["course"], found["biggest_win"], found["finished"]) == (None, [], None, False)
    assert found["best"] == {"goals": [], "assists": [], "average_rating": []} and found["development"]["judged"] == 0
    assert found["unreadable"] == []


@pytest.mark.parametrize(("played", "upcoming", "finished"), [
    ((2, 2), [], True), ((2, 1), [], False), ((2, 2), [{"friendly": False}], False), ((1, 1), [], False)])
def test_when_it_is_over(look, played, upcoming, finished):
    assert look(table=[team("SC", 1, played[0]), team("X", 2, played[1])], upcoming=upcoming)["finished"] is finished


@pytest.mark.parametrize(("date", "season"), [("2026-07-01", [2026, 2027]), ("2027-06-30", [2026, 2027]), (None, None)])
def test_season(look, date, season):
    assert look(date=date)["season"] == season


def test_best_players(look):
    season = [numbers(1, goals=3, average_rating=6.8), numbers(2, goals=3, minutes=400, average_rating=7.0), numbers(3, goals=1), numbers(4, goals=2),
              numbers(5, goals=9), numbers(6, average_rating=9.0, minutes=299)]
    squad = [person(number) for number in (1, 2, 3, 4, 6)] + [person(5, on_loan=True)]
    best = look([match("2026-09-05", 1, 0)] * 10, season=season, squad=squad, ranks={"goals": [(1, 10), (2, 11)]})["best"]
    # Fewer minutes for as many goals come first; what 5 scored on loan elsewhere doesn't count.
    assert [(one["id"], one["league_rank"]) for one in best["goals"]] == [(2, None), (1, 10), (4, None)]
    assert best["assists"] == []
    # 299 of 900 minutes are too few for a rating.
    assert [one["id"] for one in best["average_rating"]] == [2, 1]
    # A borrowed player belongs to another club but plays here.
    assert look(season=[numbers(7, goals=1)], squad=[person(7, on_loan=True, contract_club="X")])["best"]["goals"][0]["id"] == 7


def test_what_the_game_leaves_open_is_not_nothing(look):
    gone = BridgeError("no answer")
    found = look([match("2026-09-05", 1, 0)], table=gone, season=gone, ranks=gone, division=gone)
    assert found["unreadable"] == recap.PARTS
    assert [found[part] for part in ("table", "place", "points", "course", "best", "finished")] == [None, None, None, None, None, False]
    assert found["record"]["won"] == 1
    assert look(season=[numbers(1, goals=None)])["best"]["goals"] is None
    assert look(season=[numbers(1, goals=2)], ranks=gone)["best"]["goals"][0]["league_rank"] is None


def test_development(look):
    changes = {1: ("2026-08-22", "2026-11-30", 2), 2: ("2026-08-22", "2026-11-30", 5), 3: ("2026-11-20", "2026-11-30", 9),
               4: ("2026-08-22", "2026-11-30", -1), 5: None, 99: ("2026-08-22", "2026-11-30", 7)}
    found = look(squad=[person(number) for number in range(1, 7)], changes=changes)["development"]
    # Ten days prove nothing, and 99 has left the club.
    assert [(one["id"], one["change"]) for one in found["improved"]] == [(2, 5), (1, 2)]
    assert (found["better"], found["worse"], found["judged"], found["days"]) == (2, 1, 3, 100)


def test_keeps_the_managers_name_out(look):
    assert "Somebody" not in str(look())
