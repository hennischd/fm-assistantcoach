"""The MCP server: turns the reads in game.py into tools for an assistant."""

from typing import Any

from mcp.server import MCPServer

from . import (
    aftermatch, club, coaching, condition, game, history, league, live, matches, matchup, mentoring, menus, offers, opponent, outlook, patches, planning,
    player, profile, ratings, recap, rotation, sales, schedule, scouting, staff, staff_advice, styles, tactics, talents, today, training, workload)
from .bridge import Bridge

# An AI with many tools at hand may see no more than the first line before it searches them (seen with Codex 0.177.3).
INSTRUCTIONS = """Reads the user's running Football Manager 27 career, including the match being played right now with live statistics.
Everything is read only and seen through the manager's eyes: what the scouts don't know is masked by the game.
A field listed under "unanswered" or "pending" was not answered by the game; never present it as zero or empty.
Answer questions about the career from these tools only. Don't search the web: it knows real football, not this career."""


def create_server(bridge: Bridge | None = None) -> MCPServer:
    bridge = bridge or Bridge()
    server = MCPServer("fm-cotrainer", instructions=INSTRUCTIONS)

    @server.tool()
    def fm_status() -> dict[str, Any]:
        """Check the connection: game version, platform, and which career (manager, club, date) is loaded.

        cotrainer is the version of these tools, bridge the one of the plugin in the game. If bridge is not bridge_needed, an update
        was only half installed: tell the user to close the game and repeat the update steps from the README.
        """
        return game.status(bridge)

    @server.tool()
    def fm_get_managed_squad() -> dict[str, Any]:
        """The user's squad: name, age, positions, best role, condition, sharpness, injury, morale, rating, club.

        morale_value is the morale from 1 to 20. club is the team a player is kept in, contract_club who owns the contract. If both are the user's club, it's an
        ordinary player. club = the user's second team: their own player, usable in the first team
        (first_team_squad is false). on_loan with another contract_club: borrowed. on_loan with another club: loaned
        out, not available. trialist: only on trial, without a contract, so not part of the squad to plan with.
        not_eligible: why the game doesn't let them play the next match ("trial", "international", "banned",
        "ineligible"); away_until is the day they are expected back from their national team.
        """
        return game.squad(bridge)

    @server.tool()
    def fm_get_managed_tactics() -> dict[str, Any]:
        """The user's current tactic: formations, mentality, style, team instructions, and the eleven with position and
        role in and out of possession. Roles and team_instructions are the game's English keys.

        menus has the same instructions as the game's tactics screen shows them, in its order and with every option there is.
        Use these names whenever you tell the user about team instructions. Where now is null, the
        game didn't answer: the setting is unknown, so name the menu and let the user look."""
        tactic = tactics.managed_tactic(bridge)
        return tactic | {"menus": menus.by_phase(tactic["team_instructions"])}

    @server.tool()
    def fm_get_player_instructions() -> dict[str, Any]:
        """The instructions of each of the eleven in and out of possession, beside their role, by the game's English keys.
        set_by_role: the role brings it, so it can't be changed. They belong to the place: another player there gets the same."""
        return tactics.player_instructions(bridge)

    @server.tool()
    def fm_get_matches(include_friendlies: bool = True) -> dict[str, Any]:
        """The user's matches this season with score, xG, possession and shots for and against, and the next fixtures.

        Friendlies say little about a tactic: leave them out of a judgement or say that they are in it.
        """
        return matches.matches(bridge, include_friendlies)

    @server.tool()
    def fm_get_match(match_index: int) -> dict[str, Any]:
        """One played match in depth: both teams' statistics and every player who took part with rating, numbers and, for
        the user's starters, position and role in both phases (started is false for substitutes). For about the last five matches also
        the analysts' key findings and the player of the match. match_index comes from fm_get_matches."""
        return matches.match(bridge, match_index)

    @server.tool()
    def fm_analyse_match(match_index: int | None = None) -> dict[str, Any]:
        """What worked in a played match, what didn't, and how it went after each advice, by the co-trainer's rules of thumb.
        Without match_index the latest match.

        deserved holds the result against the chances. usual_for and usual_against are averages of up to eight earlier competitive
        matches, null with fewer than three. advice is null if the match wasn't followed in the live view. Its items are the
        staff's advice and our own suggestions (by "own"): followed is null if it can't be told; verdict compares the xG
        difference per half hour before and after, "unknown" if too little was read. With aim "concede_less" (holding a result,
        dealing with crosses) only the opponent's xG counts, and "held" means they created next to nothing before and after. tally counts these over all kept matches.
        A verdict is no proof: only one way was played, and a team often recovers after a bad spell anyway. Say so."""
        return aftermatch.analyse(bridge, match_index)

    @server.tool()
    def fm_get_current_match() -> dict[str, Any]:
        """The user's match being played right now: score, minute, both teams' statistics, the user's players with rating,
        numbers, condition, position and role, the bench, bookings and goals, and what the staff advises ("advice").
        suggestions are the co-trainer's own rules of thumb, as the page shows them: who could come off for whom and which
        team instructions to change, with the reason and what the staff says on the same. as_planned: the plan before the match named the same change. no_changes says
        that the substitutions ("changes") or the times allowed for them ("windows") are used up: then suggest none. "now" is the saved tactic, which
        may not show changes made during the match.
        running is false while no match is open. Best asked while the match is paused, as reading takes some seconds."""
        return live.current(bridge)

    @server.tool()
    def fm_compare_matches(
        matches_a: list[int] | None = None, matches_b: list[int] | None = None, last: int = 5, include_friendlies: bool = False,
    ) -> dict[str, Any]:
        """Two groups of the user's played matches side by side, such as before and after a change of tactic: results and
        averages per match with possession, shots, xG and chance quality. Give match_index lists from fm_get_matches, or
        neither: then b is the last few matches and a all before them. last and include_friendlies count only then.

        change is b minus a. xg_per_shot is how good the average chance was, over all shots of the group. Say how many
        matches stand behind it: with a handful, chance and the opponents' strength explain most differences.
        """
        return matches.compare(bridge, matches_a, matches_b, last, include_friendlies)

    @server.tool()
    def fm_get_squad_planning() -> dict[str, Any]:
        """Who should play and where the squad is thin, worked out by the co-trainer from the game's stars and today's shape.

        places: each place of the current tactic with its holder, who is better and who is on par. current_available is
        false if the holder is injured, banned or loaned out. score is the stars corrected for condition, sharpness, form and
        morale: our own rule of thumb, say so.
        positions: cover for each position, two players wanted per place. Each player counts for one position only, so
        players covers all positions at the same time; elsewhere lists who could play here too but is counted elsewhere.
        staying leaves out borrowed players. Injured players count as cover, as they come back; expected_absence says when.
        """
        return planning.planning(bridge)

    @server.tool()
    def fm_get_squad_outlook() -> dict[str, Any]:
        """Which positions of the user's tactic become a problem within one or two years, why, and who of the club could step up.

        positions, the most pressing first: covered counts today's players, then who is still there and not too old in one
        year and in two, against wanted. leaving names who is lost by then: reason "contract" (it ends, unless renewed), "loan"
        (goes back to their club; buy_option as the game words it), "age". contract_until null: unknown, as for the second team. successors are players of the club, those out on loan and in the
        second team included: ready now, or expected to be good enough within two years. counts_at: counted at another
        position, which would then lack them. steps: "renew", "loan" (keep the borrowed player or find another), "develop", "sign".
        players has the same facts for everyone. Injured players count, as they come back; expected_absence says when. growth is how far the coaches' potential stars lie above the ability stars.
        From which age a player counts as too old, and how fast young ones grow, are the co-trainer's own rules of thumb
        (guide), not the game's: say so. unreadable: what the game didn't answer, so never call that fine.
        """
        return outlook.outlook(bridge)

    @server.tool()
    def fm_check_talents() -> dict[str, Any]:
        """How the user's young players come along: who improves, who stands still, who needs playing time or a loan, and why.

        players, those with something to do first. trend: "up", "flat", "down", "injured" (can't train, so not judged), or "open"
        (too little known yet). first_impression true: only the arrows the game shows now (rising, falling), because fewer than
        guide.enough_days are kept; say so and don't call it a trend. record: change in attribute points between two kept days.
        playing: minutes in this season's competitive matches and their share in per cent; null when the game counts them
        elsewhere, as in the second team, so never call that none. loan: the club a player is lent to and how much they play.
        counts_at: the position the squad planning counts them at. steps: "recover", "play" (give minutes), "loan" (lend out),
        "second_team" (check the minutes there, else lend out), "check_loan" (hardly plays there), "train", "renew", "keep" (next in
        line for a gap of today, so no loan). steps_up: where they can step up within two years; a loan until then is fine, a sale isn't.
        other_loans aren't judged. When something counts is the co-trainer's own rule of thumb (guide), not the game's: say so.
        unreadable: what the game didn't answer. fm_get_player_development and fm_suggest_mentoring_groups tell more.
        """
        return talents.talents(bridge)

    @server.tool()
    def fm_find_sale_candidates() -> dict[str, Any]:
        """Who the user could sell for money without the best eleven getting weaker, and who should stay. Use it for any question
        about selling players or raising a transfer budget.

        candidates by level: "sell"; "later" (injured, out on loan, a "fresh" contract, or new cover who is out for long or borrowed); "replace" (cover gets thin, only with a
        replacement). takes_over: who moves into the best eleven or the cover, empty if nobody has to. against "cover": have of
        wanted are left at the position; stand_in true: not good enough to count there, but the next best; moved names who has to move over from there to
        the player's own position, which leaves the gap. for: "listed" (on the transfer list), offers, interested clubs, a contract that
        ends, age, and why they can be spared: "covered", "not_counted" or "eleven" (it stays about as strong). keep: "eleven" (it loses so many points of the index; null: a place stays
        empty), "loans" (needed once the borrowed players leave), "injuries" (needed while others are out for long), "talent",
        "successor" (can step up within two years). together: who can go all at once; the others are judged one by one.
        value, wage and agreed_playing_time are texts as the game writes them; value_from and value_to are its value as numbers in
        currency. A value isn't an offer, the board decides how much of a fee reaches the transfer budget, and resale shares
        aren't deducted: say so. borrowed players can't be sold; without_value weren't judged. All limits (guide) are the
        co-trainer's own rules of thumb, not the game's: say so. Whether a transfer window is open isn't read. Can take half a minute."""
        return sales.sales(bridge)

    @server.tool()
    def fm_get_penalty_takers() -> dict[str, Any]:
        """Who takes the user's penalties, in order, and which staff member chose them."""
        return tactics.penalty_takers(bridge)

    @server.tool()
    def fm_get_squad_contracts() -> dict[str, Any]:
        """The first team's contracts: length, wage, bonuses, clauses, agreed playing time, value, transfer status, how many clubs
        are interested, how many offers there are, loan terms, home-grown status and whether they expect an international
        call-up. Texts and amounts are as the game writes them, in its display language. For renewals look at
        contract_until, for wage risks at wage_changes (each_year, after_promotion, after_relegation)."""
        return player.contracts(bridge)

    @server.tool()
    def fm_get_players_out_on_loan() -> dict[str, Any]:
        """The club's players out on loan: where, until when, who pays, appearances and average rating there."""
        return player.out_on_loan(bridge)

    @server.tool()
    def fm_get_player_record(player_id: int) -> dict[str, Any]:
        """One first-team player's form match by match this season, career season by season and per club, and which clubs are
        interested. player_id comes from fm_get_managed_squad."""
        return player.record(bridge, player_id)

    @server.tool()
    def fm_get_club_finances() -> dict[str, Any]:
        """The club's money: balance, transfer and wage budget, income and expenditure of the season by kind, wages by squad
        status with the advised maximum, projections for the next seasons, and debts. Amounts as numbers are in currency,
        wages per week. To check whether a signing fits, compare the fee with transfer_budget and the wage with
        wage_budget_left_per_week. The projections are the game's. Wages given as text, here and in every other tool, are per
        wage_texts_are_per (week, month or year, as set in the game; null if unknown): convert before comparing them."""
        return club.finances(bridge)

    @server.tool()
    def fm_get_transfer_offers() -> dict[str, Any]:
        """The open transfer and loan offers with fee, wage share, duration, clauses, options and purchase terms, for players of all the
        club's teams (direction for_own_player, club is the one asking) and those the user has made (by_user, club is the one asked).
        Texts and amounts are as the game writes them, in its display language. money holds the fee and what goes with it. The figure
        in brackets there is unexplained, perhaps for a player who isn't playing: never explain it as a fact. counted is the game's own number: if
        it is higher than the offers listed, say that some are missing. What the player thinks of the offer is in the text of the
        inbox message (fm_get_inbox). For whether to accept, compare with contract, wage and value, and for a loan with the playing
        time the player gets here."""
        return offers.offers(bridge)

    @server.tool()
    def fm_get_transfer_clauses() -> dict[str, Any]:
        """Clauses and instalments from past transfers and loans: options to buy, sell-on shares, bonuses, payments still due.
        user_is_buyer says which side the user's club is on. details, in the game's display language, tell who pays."""
        return club.transfer_clauses(bridge)

    @server.tool()
    def fm_get_board_view() -> dict[str, Any]:
        """What the board and the supporters think of the user's work, the goals the board has set, what the club stands for, and
        promises made to the board."""
        return club.board(bridge)

    @server.tool()
    def fm_get_club_facilities() -> dict[str, Any]:
        """Training, youth and corporate facilities, stadium with planned works, and the club's teams."""
        return club.facilities(bridge)

    @server.tool()
    def fm_get_league_table() -> dict[str, Any]:
        """The table of the user's league. Before the first matchday everybody has 0 points and the order means nothing."""
        return league.table(bridge)

    @server.tool()
    def fm_review_season() -> dict[str, Any]:
        """The user's season so far, or as a whole once finished is true: place and table, results, best players and who improved.
        Use it for any look back at the season. The page draws the same as a picture to save and share: club menu, season review.

        record, competitions and biggest_win are about competitive matches; record's xg is per match. course: the league matches
        with the points they had brought by then. place is null before the first matchday. best: up to three players each, null if
        the game didn't answer; average_rating only from guide.minutes per cent of the possible minutes on; league_rank: their place
        among the league's guide.top best, by league matches alone. Players on loan elsewhere or no longer at the club are missing.
        development: change is in attribute points since the day named, only for players with guide.enough_days days kept (judged
        says how many; 0: too early to tell, so say that). These two limits are the co-trainer's own rules of thumb: say so.
        unreadable: parts the game didn't answer; never present them as zero."""
        return recap.recap(bridge)

    @server.tool()
    def fm_get_rival_squad(team: str) -> dict[str, Any]:
        """The squad of another club in the user's league, by name or a clear part of it: age, positions, average rating, value and how
        well the scouts know each player, what they recommend and their stars."""
        return league.rival_squad(bridge, team)

    @server.tool()
    def fm_get_rival_player(team: str, name: str) -> dict[str, Any]:
        """One player of another club in the user's league with the attributes the scouts know. A range such as "9-12" means
        that they aren't sure."""
        return league.rival_player(bridge, team, name)

    @server.tool()
    def fm_get_rival_matches(team: str) -> dict[str, Any]:
        """The matches of another club in the user's league this season with score, xG, possession and shots, and its next ones."""
        return league.rival_matches(bridge, team)

    @server.tool()
    def fm_get_league_performance() -> dict[str, Any]:
        """All clubs of the user's league by their averages per league match: goals, xG, possession and shots for and against, best
        xG difference first. With few matches chance decides: say how many there are."""
        return league.performance(bridge)

    @server.tool()
    def fm_get_league_leaders(limit: int = 10) -> dict[str, Any]:
        """The best players of the user's league by goals, assists, rating, xG, xA, key passes, dribbles, tackles, interceptions
        and more, league matches only, and the ranks of the user's own players ("own"). Each ranking ends after 100 players:
        who isn't in it is unknown, not 0. After a few matchdays the numbers say little."""
        return league.leaders(bridge, limit)

    @server.tool()
    def fm_get_cups() -> dict[str, Any]:
        """The user's cups: the current round with all its ties. A score of null means not played yet."""
        return league.cup(bridge)

    @server.tool()
    def fm_get_competitions() -> dict[str, Any]:
        """The competitions the user's team is in, and the playable leagues of this career by country."""
        return league.competitions(bridge)

    @server.tool()
    def fm_get_inbox(limit: int = 20, with_text: bool = True) -> dict[str, Any]:
        """The newest messages of the inbox with date, title, sender, whether the user has read them and, of those read, the text.
        The place to look for transfer and loan offers for the user's players: which clubs asked and what the player thinks of it.
        Offers can be older than the newest 20 messages, so ask with limit 60 for them. A message without text is unread: the user has
        to open it in the game first. Fees, wage shares and clauses are often not in the text, and an old
        message doesn't tell whether an offer still stands: fm_get_transfer_offers has both.
        Agents also offer players here: they want to sell, so check their praise. with_text false gives titles only, faster."""
        return league.inbox(bridge, limit, with_text)

    @server.tool()
    def fm_get_other_team(team: str, player_id: int | None = None) -> dict[str, Any]:
        """The club's second or youth team, by name or a clear part of it such as "U19": each player's stars now and potential
        (0 to 5, as the coaches see them), match and training rating, best role per phase with its index, contract, wage, value, transfer
        status, loan, minutes, injury and fitness. With player_id one of these players in full, with every attribute and role. Good for who is ready
        for the first team or better off on loan. A whole team takes about 15 seconds.

        A field left out has no value or is 0. 0 stars mean below first-team level. No minutes: the game doesn't seem to count youth matches,
        so never say that such a player doesn't play. name is the role as the game shows it. index, base and weights as in
        fm_rate_squad_roles: our own guide values, say so. rising and falling count the arrows on the attributes. loan names the club
        the player is at now (club) and the one the player belongs to (from). in_first_team_squad_screen:
        the user already has the player on the first team's squad screen, and may play them there. unread names what the plugin in the game is still too old for."""
        return ratings.other_team(bridge, team, player_id)

    @server.tool()
    def fm_get_season_statistics() -> dict[str, Any]:
        """The first team's competitive season so far: appearances, minutes, goals, assists, xG, xA, yellow cards, average rating."""
        return player.season(bridge)

    @server.tool()
    def fm_get_scouting_results() -> dict[str, Any]:
        """What the user's scouts have found: every player of the scouting centre with recommendation, stars, value, wage demand,
        best position and role, pros and cons, and whether they'd come. stars run from 0 to 5 measured against the user's squad;
        while the scouts aren't sure they are the middle of a range. interest says whether the player would join."""
        return scouting.found(bridge)

    @server.tool()
    def fm_get_recruitment_focuses() -> dict[str, Any]:
        """The scouts' assignments: area, ages, who works on them, whom they recommend, and what the game advises."""
        return scouting.focuses(bridge)

    @server.tool()
    def fm_recommend_players(position: str | None = None, include_league: bool = True, limit: int = 3) -> dict[str, Any]:
        """Players who would be no worse than the present holder of each place in the user's tactic. position narrows it to one,
        such as "DC" or "AMR". Takes about half a minute with the league, a few seconds without.

        from_scouts: players the scouts brought up. stars_here are the game's stars for this place's role in both phases, directly
        comparable with holder_stars. from_league: players of the other clubs in the league, picked by key attributes; stars are
        their overall stars, only a rough comparison. They needn't be for sale.
        key_attributes_met of key_attributes reach the level of the user's own best players; below names the others.
        within_transfer_budget compares the upper end of the value with the budget; null if there is no figure. For wages see
        fm_get_club_finances, for interest and pros and cons fm_get_scouting_results. An empty list means nobody known is better,
        not that nobody exists: the game's whole player search isn't read. missing_roles: roles whose key attributes aren't known yet,
        there from_league stays empty.
        """
        return scouting.recommendations(bridge, position, include_league, limit)

    @server.tool()
    def fm_rate_squad_roles(position: str | None = None, role: str | None = None, phase: str = "in_possession") -> dict[str, Any]:
        """How well the user's players suit the game's roles: an index from 0 to 100, each player with their best three roles, the best
        first. position ("DC", "AMR") and role (the game's English key, "BallPlayingCentreBack") narrow it down; phase is
        in_possession or out_of_possession. Takes about 20 seconds.

        base mixes the attributes the game marks for the role and, half as much, its stars for the role. index moves it by a few points
        for a season's match rating (counts in full from 900 minutes) and a training rating above or below 7.0; what isn't known is
        left out. last_season is empty for the time before the career began, the game has no ratings for it. The weights are our own guide values, not the
        game's: say so. Differences below 3 mean little. development: points gained or lost over all attributes, between the days the
        co-trainer kept, so a since after 1 July isn't the whole season; null means there is nothing to compare yet, not that a player
        stood still. rising and falling count the arrows the game shows now. roles_without_attributes are rated by the rest."""
        return ratings.best_roles(ratings.rate_squad(bridge), position, role, phase)

    @server.tool()
    def fm_compare_scouted_roles(
        position: str | None = None, role: str | None = None, phase: str = "in_possession", league: bool = False, limit: int = 15) -> dict[str, Any]:
        """The scouts' players (or with league the other clubs of the league) against the best of the user's own for the same role.
        Arguments as in fm_rate_squad_roles. Takes about half a minute.

        difference is index minus own_best, both only from attributes and the game's stars for the role, for the league from
        attributes alone, so this index isn't comparable with the one of fm_rate_squad_roles. An attribute the scouts only know as a
        range counts with its middle, and who lacks a key one is left out. Our own guide values: say so."""
        found = ratings.best_roles(ratings.rate_league(bridge) if league else ratings.rate_scouted(bridge), position, role, phase)
        return found | {"players": found["players"][:limit]}

    @server.tool()
    def fm_suggest_mentoring_groups(max_groups: int = 4, include_borrowed: bool = True) -> dict[str, Any]:
        """Mentoring groups of three for the user's players up to 23, beside the present ones, from the personalities, the standing in
        the squad and the social groups the game shows. The user sets the groups up in the game.

        A player can be in one mentoring group only. So suggested takes the place of present and never comes on top of it: name the
        players who must leave their present group first (must_leave in present, group_now in suggested), and never put a player into
        two groups in advice of your own. A present group without must_leave can stay, and exists marks a suggestion already set up.

        example rates a personality from 0 (bad) to 5 (professional and determined). influences lists who should pull whom up or
        down. The ratings, scores and the choice are our own rule of thumb: say so, and that the game decides the real effect.
        effect_now is the game's present effect on each player; its four words are read off one mentoring screen. Borrowed players
        count half, as they develop for another club. good_example_already: young players with nothing more to learn here.
        """
        return mentoring.groups(bridge, max_groups, include_borrowed)

    @server.tool()
    def fm_get_opponent_report() -> dict[str, Any]:
        """The scouts' report on the next opponent: assessment, strengths, weaknesses, key player, expected formation and style."""
        return opponent.report(bridge)

    @server.tool()
    def fm_get_staff_tactical_advice() -> dict[str, Any]:
        """What the assistant in the game advises for the next match, in the game's own words: advice on the team instructions
        and against single opponents, and the opposition instructions the user has set. Read it for every plan against the next
        opponent, to say where you agree with it and where not. against names the match it is for, if the game says so.

        Advice the user has taken seems to leave the list, so a short or empty one can mean that much of it is set already:
        compare with the tactic, and never take it for agreement with you. Before a match the advice on single opponents comes
        days earlier than that on the team instructions. opposition_instructions_advised repeats much of advice in other words:
        count it once."""
        return staff_advice.advice(bridge)

    @server.tool()
    def fm_suggest_lineup_for_next_match() -> dict[str, Any]:
        """The eleven suggested against the next opponent, for the user's present tactic, with the reasons. Use it for any question
        about who should start next. topics are the findings of the scouts' report behind it, with their evidence. Per place:
        index (0 to 100, how well the player suits the roles), against (points for what this opponent asks for), shape (points
        lost to missing fitness), total, and instead_of, the player set up now. These are the co-trainer's rules of thumb, not
        the game's, and no promise of a result. No reasons on a changed place: only the eleven as a whole gets better.
        substitutions is the plan for this eleven: who should come on around minute 60 and 75 and for whom, from workload, condition
        and the match after (next_match). Use it for questions about planned changes before kick-off. A change without reasons
        only gives match practice to the one who comes on, if the match allows it. without_cover: worn, but nobody to replace them.
        condition_counts false: the match is too far off for today's condition, so advise to ask again before it.
        formations_against_them: big chances per 90 minutes others had against this opponent, from few matches. Can take half
        a minute."""
        return matchup.suggest(bridge)

    @server.tool()
    def fm_plan_rotation() -> dict[str, Any]:
        """Who should play and who should rest over the user's next three or four matches, with reasons. Use it for any question
        about rotation, resting players or a busy schedule beyond the next match.

        matches, the next first: its lineup is that of fm_suggest_lineup_for_next_match with the same changes. importance.why says how
        much a match counts; for a cup ask the user, it counts like the league here. days: since the match before. rests: who makes
        way, for whom (instead) and why; the reason "talent" is optional, it only gives a talent playing time. early: starts all the
        same, but should come off around that minute; minute null means no replacement was found. calm: set if nobody has to rest,
        with the figures why; say so plainly. avoid: not starting, but too worn to come on either. worn_too: worn as
        well, but beyond the changes a match allows. back: fit again, on the bench
        first. out: "injured", "banned" or "maybe_back". points are the co-trainer's index for the place.
        players: the plan for each in every match, with minutes_before, the minutes expected in the 14 days before it. These are
        estimates. All limits (guide) are the co-trainer's own rules of thumb, not the game's: say so. Later opponents, new injuries
        and international matches aren't considered, so advise to ask again after each match. Can take half a minute."""
        return rotation.rotation(bridge)

    @server.tool()
    def fm_get_goal_analysis() -> dict[str, Any]:
        """How the user's goals and those against came about: minutes, places, kinds of shots and assists, the analysts' findings,
        and the formations used and faced. Friendlies are in it."""
        return opponent.analysis(bridge)

    @server.tool()
    def fm_get_tactic_effectiveness() -> dict[str, Any]:
        """The game's own rating of the user's first tactic slot in per cent: players' ability and suitability, their buy-in, how
        well they understand each part (from training and from matches), and readiness for the next match, with advice where
        there is any. in_use is false if the user plays another slot now."""
        return tactics.effectiveness(bridge)

    @server.tool()
    def fm_get_team_sheet() -> dict[str, Any]:
        """The eleven and the bench as set now."""
        return tactics.bench(bridge)

    @server.tool()
    def fm_get_upcoming() -> dict[str, Any]:
        """This week's calendar, the next five matches, the rules of the next one (substitutes, who may play), the league's rules
        for the squad, and who expects an international call-up. Whether the squad meets its rules isn't known: don't
        claim it."""
        return league.upcoming(bridge)

    @server.tool()
    def fm_get_unread_messages() -> dict[str, Any]:
        """The unread messages of the inbox with date, title and sender. The messages stay unread. Nothing else of the inbox
        is read."""
        return league.unread_messages(bridge)

    @server.tool()
    def fm_get_managed_training() -> dict[str, Any]:
        """The training plan of this and next week day by day, and every player's individual training: position, roles,
        additional focus, intensity, workload and training rating. No rating (null) is common for injured players."""
        return training.managed_training(bridge)

    @server.tool()
    def fm_suggest_training_plan() -> dict[str, Any]:
        """A training plan for the next four weeks from the user's fixtures, tactic and starting eleven, three sessions a day.
        Sessions have the game's English names in snake_case; use the names in the user's language. areas are the tactical
        sessions, the weakest first, with learned (per cent, how well the team knows it by the game's rating) and average (the
        starters' attributes behind it). basis names which of the two decided what is weak. Weak ones get more places, except
        left_out ones, which this tactic hardly uses. same_as names an earlier week with the same sessions. match_assumed: no
        fixture is known that far ahead, so a match on Saturday is assumed. The plan and the averages are our own guide
        values, not the game's: say so. Nothing is changed in the game; the user enters the plan there. If the game greys out a
        match preparation session, it seems to be set already on another day since the last match, even in an earlier week:
        the user has to replace it there first."""
        return schedule.training_plan(bridge)

    @server.tool()
    def fm_suggest_styles() -> dict[str, Any]:
        """Which styles of play suit the user's starting eleven, and which areas of the tactic its players hold back.
        styles come best first, with the average of the attributes (1 to 20) each asks for, strengths, gaps and the players who
        suit it least. current is the one closest to the team instructions, clearly_better means at least 0.3 above it and as
        good as the best. recommended_by_game are the styles the game itself advises, in its order. areas are only the weak
        ones; learned is the game's rating in per cent of how well the team knows them, better_role a role at
        the same position the game gives the player more stars for. Which attributes count is our own guide value, not the
        game's: say so. Smaller differences mean little. Nothing is changed in the game."""
        return styles.style_check(bridge)

    @server.tool()
    def fm_get_squad_condition() -> dict[str, Any]:
        """How fit and available each player is: condition, sharpness, match load, injury with expected absence, injury
        risk reason, active bans, status icons and morale. shortest_absence_days is the
        lower end of the time still to go, counted from today, so don't take the days since the injury off it."""
        return condition.squad_condition(bridge)

    @server.tool()
    def fm_get_player_development(player_id: int) -> dict[str, Any]:
        """How a player of the user's squad develops: the coaches' progress report, visible attributes and own training.

        improvement_level is the arrow on the player's profile: 1 slightly up, -1 slightly down, 0 none. The game may use
        larger numbers for steeper arrows. training is null for a player out on loan. feet and positions have a level from 1 (not at
        all) to 6 (best). ability_stars and potential_stars are the coaches' view as a range from 0 to 5. focus lists the
        attribute_ids the additional focus trains, focus_options what else could be trained. The game doesn't say how much a
        focus brings. Without first-team status feet, traits, stars and focus are missing.
        player_id comes from fm_get_managed_squad.
        """
        return condition.player_development(bridge, player_id)

    @server.tool()
    def fm_get_player_changes(player_id: int) -> dict[str, Any]:
        """Which attributes of a player of the user's squad rose or fell since the co-trainer first looked, with the game
        date by which it showed. Every call also keeps today's attributes. since is the first day kept: before it nothing
        is known, so few or no changes early on don't mean that a player stood still."""
        history.record(bridge)
        return history.player_changes(bridge, player_id)

    @server.tool()
    def fm_get_player_happiness(player_id: int) -> dict[str, Any]:
        """What a player of the user's squad is happy or unhappy about, and their view of their playing time.

        Read negatives first: a serious complaint can stand there while every area says the player is content.
        """
        return condition.player_happiness(bridge, player_id)

    @server.tool()
    def fm_get_club_staff() -> dict[str, Any]:
        """The staff of the user's club with job, contract, wage and attributes from 1 to 20, and how many posts per
        department are taken and allowed. The user is in the list too. To judge someone, weigh the attributes their job
        needs: "working_with_youngsters" matters for a youth coach, "judging_potential" for a scout.
        levels are the words the game shows for the numbers: give both, as in "good (12)", in the user's language.
        fm_find_coaches looks for coaches of other clubs."""
        return staff.club_staff(bridge)

    @server.tool()
    def fm_get_staff_key_attributes() -> dict[str, Any]:
        """The attributes that matter most for each staff job, as the game marks them on a staff profile."""
        return staff.key_attributes(bridge)

    @server.tool()
    def fm_get_training_stars() -> dict[str, Any]:
        """The nine training areas with their stars, workload and coaches. An area has the stars of its best coach; a
        second coach only lightens the workload."""
        return coaching.training_stars(bridge)

    @server.tool()
    def fm_suggest_coach_assignments() -> dict[str, Any]:
        """The best way to spread the present coaches over the nine training areas, with stars and workload before and
        after, and which coaches change areas. Stars in areas a coach doesn't hold now are our own estimate, usually
        within half a star: say so. The user has to make the changes in the game."""
        return coaching.best_assignment(bridge)

    @server.tool()
    def fm_find_coaches(area: str, target_stars: float | None = None, limit: int = 10) -> dict[str, Any]:
        """Candidates for one training area (names as in fm_get_training_stars), for wishes like "goalkeeping training to
        5 stars": give that as target_stars. For "who improves tactical defending" leave it out: then half a star more
        than now is the target. An area at 5 stars can't get better, another coach only eases its workload.
        They come from the staff search as the user has it filtered in the game, clubless people worldwide included, and from
        the clubs of the user's division, best first. needed names what the area's stars hang on.

        reaching counts who meets the target. If it's 0, the candidates are the best there are: say so and with how many
        stars. Stars are our own estimate for coaching this area alone, usually within half a star: say that too.
        Say of each whether they're free (free) or until when they have a contract. Whether they would come is unknown.
        looked_at counts the people read. Always read live, which takes about a minute, longer right after loading a save."""
        return coaching.candidates(bridge, area, target_stars, limit)

    @server.tool()
    def fm_estimate_new_coach(
        coach_id: int | None = None, attributes: dict[str, int] | None = None, areas: list[str] | None = None,
        leaving_coach_id: int | None = None,
    ) -> dict[str, Any]:
        """How the training stars would change with a new coach, optionally in place of one who leaves.

        coach_id is someone found with fm_find_coaches; for anyone else give attributes instead. They are from 1 to 20
        under the names of fm_get_club_staff; needed are attacking, defending, possession, tactical, technical,
        tactical_knowledge, goalkeeping, fitness, set_pieces, determination, authority, motivating.
        Without areas the coach gets the one where they gain most. This is our own estimate, usually within half a star
        for one area: always say so.
        """
        if coach_id is not None:
            attributes = {name: value for name, value in staff.person(bridge, coach_id)["attributes"].items() if value}
        return coaching.with_new_coach(bridge, attributes or {}, areas, leaving_coach_id)

    @server.tool()
    def fm_check_workload() -> dict[str, Any]:
        """Who of the user's players needs a rest or match practice, with reasons, the days between the next matches, and
        whether the training plan leaves room to recover around them.

        level: "rest", "ease" (spare them, or halve their intensity unless half_intensity is true already), "watch",
        "match_practice". In reasons, minutes are those of the last 14 days, no_match means none in 14 days, and game_risk
        is the injury risk factor the game names. Players who don't stand out are left out. limits are
        the co-trainer's own guide values, not the game's: say so when you rely on them. plan is null if the session names
        are in a language this tool doesn't know.
        """
        return workload.workload_check(bridge)

    @server.tool()
    def fm_check_today() -> dict[str, Any]:
        """What needs the user's attention now, at most five topics, the most urgent first. Start here when they ask what to do next.

        topic: "eleven" (starters who can't play, empty places), "offers" (clubs that made an offer for a player), "load" (who
        needs a rest), "mood" (low morale, with what bothers them), "contracts" (ending within a year), "plan" (training that
        gets in the way of recovery around a match). urgency: "now", "soon", "later", by the co-trainer's own guide values, not
        the game's. less_urgent: topics left out for space. unreadable: what the game didn't answer, so never call that fine.
        """
        return today.today(bridge)

    @server.tool()
    def fm_check_patches(since: str | None = None) -> dict[str, Any]:
        """Which changes of the game's updates touch the user's current tactic, and what to look at. since: the version
        the tactic last worked on ("27.1.1"), to leave out older changes.

        change is what Sports Interactive announced, check is only the co-trainer's reading of it, both per language.
        newer_than_known: the game has an update this tool doesn't know, so look up its change list.
        """
        return patches.patch_check(bridge, since)

    @server.tool()
    def fm_get_search_profiles() -> dict[str, Any]:
        """For each place in the user's tactic, the attributes to look for in the game's player search with lowest values.

        The values are guide values: how good the user's own best players for that place are. The user enters them in the
        game's search. missing_roles: roles whose key attributes haven't been read from the game yet, so no profile.
        """
        return profile.search_profiles(bridge)

    return server


def main() -> None:
    create_server().run()


if __name__ == "__main__":
    main()
