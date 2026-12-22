"""The reads known to leave the game as it was. The plugin refuses all others by the same list, reads.json."""

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_LIST = json.loads(Path(__file__).with_name("reads.json").read_text(encoding="utf-8"))


def unchecked(params: Sequence[tuple[str, Any]]) -> str | None:
    """The first part of a query that isn't on the list, None if all of it is."""
    given = [(name, str(value)) for name, value in params if value is not None]
    single = dict(given)
    if "itemAs" in single or "refList" in single or ("base" in single and "list" in single):
        return "itemAs, refList, or base and list together"
    place, path = single.get("root", "Human"), single.get("base") or single.get("list")
    if path:
        place += "/" + re.sub(r"\[(UniqueId=)?\d+\]", "[]", path)
    if place not in _LIST["reads"]:
        return place
    asked = [
        *((name, _LIST["reads"][place]) for name in single.get("props", "").split(",")),
        *((value.split(":", 1)[0], _LIST["contexts"]) for name, value in given if name == "ctx"),
        *((value, _LIST["references"]) for name, value in given if name == "ref"),
        *((value, _LIST["ranges"]) for name, value in given if name == "each")]
    return next((name for name, known in asked if name not in known), None)
