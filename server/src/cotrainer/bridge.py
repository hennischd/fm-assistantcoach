"""Client for the bridge plugin running inside the game."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence
from typing import Any

DEFAULT_URL = "http://localhost:5127"

# Reading the game's person search seems to rerun it: afterwards the user's staff search screen showed players.
# Locked until there is a way to read it that leaves the game's screens alone.
_LOCKED = "humanpersonsearch"


class BridgeError(Exception):
    """The game can't be asked, or refused the question. The message is meant for the user."""


class Bridge:
    def __init__(self, url: str | None = None, timeout: float = 80):
        self.url = (url or os.environ.get("COTRAINER_BRIDGE_URL") or DEFAULT_URL).rstrip("/")
        self.timeout = timeout
        # Never through a proxy: the bridge is on this machine.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(self, path: str, params: Sequence[tuple[str, Any]] = ()) -> Any:
        """GET an endpoint. Parameters that are None are left out; a name may repeat (ctx, ref)."""
        if path == "/get" and any(_LOCKED in str(value).lower() for _, value in params):
            raise BridgeError("The game's search lists are locked: reading them can change the search screens in the game.")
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


def _text(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)
