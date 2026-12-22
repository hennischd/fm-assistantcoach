"""Client for the bridge plugin running inside the game."""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from .reads import unchecked

DEFAULT_URL = "http://localhost:5127"

# How long a look at the manager's team counts, in seconds.
_TEAM_CHECK = 1.0


class BridgeError(ToolError):
    """The game can't be asked, or refused the question. The message is meant for the user.

    Of any other error the MCP library hides the message from the assistant.
    """


class Bridge:
    def __init__(self, url: str | None = None, timeout: float = 80):
        self.url = (url or os.environ.get("COTRAINER_BRIDGE_URL") or DEFAULT_URL).rstrip("/")
        self.timeout = timeout
        self._team_checked = float("-inf")
        # Never through a proxy: the bridge is on this machine.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(self, path: str, params: Sequence[tuple[str, Any]] = ()) -> Any:
        """GET an endpoint. Parameters that are None are left out; a name may repeat (ctx, ref)."""
        if path == "/get":
            if part := unchecked(params):
                raise BridgeError(f"Not on the list of checked reads: {part}. Unchecked reads can change the game's state.")
            if any(name in ("base", "list") for name, value in params if value is not None):
                self._require_own_team()
        return self._ask(path, params)

    def _require_own_team(self) -> None:
        """The game can take another club's team for the manager's. Its players and tactic would pass for the user's own."""
        if time.monotonic() < self._team_checked + _TEAM_CHECK:
            return
        human = self._ask("/get", [("root", "Human"), ("props", "Club.Name,Team.Name")])["values"]
        if warning := foreign_team(human.get("Club.Name"), human.get("Team.Name")):
            raise BridgeError(warning)
        self._team_checked = time.monotonic()

    def _ask(self, path: str, params: Sequence[tuple[str, Any]]) -> Any:
        query = urllib.parse.urlencode([(k, _text(v)) for k, v in params if v is not None], quote_via=urllib.parse.quote)
        try:
            with self._opener.open(f"{self.url}{path}?{query}", timeout=self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise BridgeError(f"The game's bridge answered {error.code}: {error.read().decode('utf-8', 'replace')}") from error
        except (urllib.error.URLError, ConnectionError, TimeoutError) as error:
            raise BridgeError(
                f"No bridge at {self.url}. Is Football Manager 27 running, started with BepInEx and the CoTrainer plugin?"
            ) from error
        except ValueError as error:
            raise BridgeError(f"Something else than the CoTrainer bridge answers at {self.url}.") from error


def foreign_team(club: str | None, team: str | None) -> str | None:
    """A warning if the team isn't one of the club's own, whose names start with the club's ("1. FC Köln II")."""
    if not club or not team or team.startswith(club):
        return None
    return f"The game currently gives {team} as the manager's team instead of {club}. Nothing is read until that is put right."


def _text(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)
