"""The MCP server: turns the reads in game.py into tools for an assistant."""

from typing import Any, Literal

from mcp.server import MCPServer

from . import coaching, condition, game, history, matches, staff, tactics, training
from .bridge import Bridge

INSTRUCTIONS = """Reads the user's running Football Manager 27 career through the game's own data layer.
Everything is read only and seen through the manager's eyes: what the scouts don't know is masked by the game.
A field listed under "unanswered" or "pending" was not answered by the game; never present it as zero or empty."""


def create_server(bridge: Bridge | None = None) -> MCPServer:
    bridge = bridge or Bridge()
    server = MCPServer("fm-cotrainer", instructions=INSTRUCTIONS)

    @server.tool()
    def fm_status() -> dict[str, Any]:
        """Check the connection: game version, platform, and which career (manager, club, date) is loaded."""
        return game.status(bridge)

    @server.tool()
    def fm_get_managed_squad() -> dict[str, Any]:
        """The user's squad: name, age, positions, best role, condition, sharpness, injury, morale, rating, club.

        morale_value is the morale from 1 to 20. club is the team a player is kept in, contract_club who owns the contract. If both are the user's club, it's an
        ordinary player. club = the user's second team: their own player, usable in the first team
        (first_team_squad is false). on_loan with another contract_club: borrowed. on_loan with another club: loaned
        out, not available.
        """
        return game.squad(bridge)

    @server.tool()
    def fm_get_managed_tactics() -> dict[str, Any]:
        """The user's current tactic: formations, mentality, style, team instructions, and the eleven with position and
        role in and out of possession. Roles and instructions are the game's English keys."""
        return tactics.managed_tactic(bridge)

    @server.tool()
    def fm_get_matches(include_friendlies: bool = True) -> dict[str, Any]:
        """The user's matches this season with score, xG, possession and shots for and against, and the next fixtures.

        Friendlies say little about a tactic: leave them out of a judgement or say that they are in it.
        """
        return matches.matches(bridge, include_friendlies)

    @server.tool()
    def fm_get_match(match_index: int) -> dict[str, Any]:
        """One played match in depth: both teams' statistics and every player who took part with rating, numbers and, for
        the user's starters, position and role in both phases (started is false for substitutes). match_index comes from fm_get_matches."""
        return matches.match(bridge, match_index)

    @server.tool()
    def fm_get_managed_training() -> dict[str, Any]:
        """The training plan of this and next week day by day, and every player's individual training: position, roles,
        additional focus, intensity, workload and training rating. No rating (null) is common for injured players."""
        return training.managed_training(bridge)

    @server.tool()
    def fm_get_squad_condition() -> dict[str, Any]:
        """How fit and available each player is: condition, sharpness, match load, injury with expected absence, injury
        risk reason, active bans, status icons and morale."""
        return condition.squad_condition(bridge)

    @server.tool()
    def fm_get_player_development(player_id: int) -> dict[str, Any]:
        """How a player of the user's squad develops: the coaches' progress report, visible attributes and own training.

        improvement_level is the arrow on the player's profile: 1 slightly up, -1 slightly down, 0 none. The game may use
        larger numbers for steeper arrows. training is null for a player out on loan.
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
        Candidates from other clubs can't be read: the game's search lists are locked."""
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
    def fm_estimate_new_coach(
        attributes: dict[str, int], areas: list[str] | None = None, leaving_coach_id: int | None = None
    ) -> dict[str, Any]:
        """How the training stars would change with a new coach, optionally in place of one who leaves.

        attributes are from 1 to 20 under the names of fm_get_club_staff; needed are attacking, defending, possession,
        tactical, technical, tactical_knowledge, goalkeeping, fitness, set_pieces, determination, authority, motivating.
        Without areas the coach gets the one where they gain most. This is our own estimate, usually within half a star
        for one area: always say so.
        """
        return coaching.with_new_coach(bridge, attributes, areas, leaving_coach_id)

    @server.tool()
    def fm_get(
        props: list[str],
        root: str = "Human",
        base: str | None = None,
        list_path: str | None = None,
        contexts: list[str] | None = None,
        skip: int | None = None,
        take: int | None = None,
    ) -> dict[str, Any]:
        """Read any property the game offers its own screens, for what has no tool yet.

        props are paths on a record ("Team.Name"). root is "Human" (the manager) or "game". base moves to a record under
        the root; list_path reads props on every item of a list ("Team.Players", "Team.FixtureList"); a list item is
        picked with [3] or [UniqueId=1556]. contexts are extra inputs as Name:value ("InPossession:true").
        Page long lists with skip and take. Find names with fm_find_properties.
        """
        params: list[tuple[str, Any]] = [
            ("root", root), ("props", ",".join(props)), ("base", base), ("list", list_path),
            ("skip", skip), ("take", take), ("contexts", True),
        ]
        return bridge.get("/get", params + [("ctx", context) for context in contexts or []])

    @server.tool()
    def fm_find_properties(
        filter: str, record_type: str | None = None, kind: Literal["property", "reference", "context"] = "property"
    ) -> dict[str, Any]:
        """Find the game's names containing a text ("Training"), to use with fm_get.

        With record_type ("person", "team", "club", or a name of kind "reference") it lists that record's properties
        with their types and the contexts they need. Otherwise it searches all names of the given kind.
        """
        if record_type:
            return bridge.get("/schema", [("type", record_type), ("filter", filter)])
        return bridge.get("/catalog", [("set", kind), ("filter", filter)])

    return server


def main() -> None:
    create_server().run()


if __name__ == "__main__":
    main()
