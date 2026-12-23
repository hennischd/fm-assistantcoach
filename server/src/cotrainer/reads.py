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
    # Which of two values the game takes isn't known, so a required one could be overruled.
    names = [value.split(":", 1)[0] for name, value in given if name in ("ctx", "ref")]
    if twice := next((name for name in names if names.count(name) > 1), None):
        return f"{twice} given twice"
    place, path = single.get("root", "Human"), single.get("base") or single.get("list")
    if path:
        place += "/" + _any_item(path)
    if place not in _LIST["reads"]:
        return place
    # One of these contexts has to be there, and no other place may be read with them.
    needed = _LIST["required"].get(place, [])
    if needed and not {value for name, value in given if name == "ctx"} & set(needed):
        return f"{place} without {' or '.join(needed)}"
    asked = [
        *((name, _LIST["reads"][place]) for name in single.get("props", "").split(",")),
        # A context is on the list with any value (Name) or with a single one (Name:value).
        *((name if (name := value.split(":", 1)[0]) in _LIST["contexts"] else value, [*_LIST["contexts"], *needed])
          for kind, value in given if kind == "ctx"),
        *((_any_item(value), _LIST["references"]) for name, value in given if name == "ref"),
        *((value, _LIST["ranges"]) for name, value in given if name == "each")]
    return next((name for name, known in asked if name not in known), None)


def _any_item(path: str) -> str:
    """The path with every list item picked by number or id written the same way."""
    return re.sub(r"\[(UniqueId=)?\d+\]", "[]", path)
