"""Turns the numbers the game stores into names. Never uses the game's texts, which change with the display language."""

import math
import re
from functools import cache
from typing import Any

from .bridge import Bridge

IN_POSSESSION_ROLES = "FM.UI.InPossessionRole"
OUT_OF_POSSESSION_ROLES = "FM.UI.OutOfPossessionRole"

# Bits 0 to 14 of a position mask; bit 20 marks the left and bit 21 the right of several central slots.
_POSITIONS = ["GK", "SW", "DR", "DL", "DC", "WBR", "WBL", "DM", "MR", "ML", "MC", "AMR", "AML", "AMC", "ST"]
# German for the lines, where it differs.
_LINES = {"TW": "GK", "LIB": "SW", "V": "D", "FV": "WB", "OM": "AM"}
_LEFT, _RIGHT = 1 << 20, 1 << 21


def position(mask: int | None) -> str | None:
    """"DC", or "DC (left)" for one of several central slots. None for no or more than one position."""
    names = [name for bit, name in enumerate(_POSITIONS) if mask and mask & 1 << bit]
    if mask is None or len(names) != 1:
        return None
    side = " (left)" if mask & _LEFT else " (right)" if mask & _RIGHT else ""
    return names[0] + side


def positions(shown: str | None) -> set[str]:
    """The positions in a text such as "V/FV (RL), ST (Z)", which the game writes in German or English."""
    found = set()
    for group in (shown or "").split(","):
        match = re.fullmatch(r"\s*([A-Z/]+)\s*(?:\(([RLZC]+)\))?\s*", group)
        for line in match[1].split("/") if match else []:
            line = _LINES.get(line, line)
            if line in ("GK", "SW", "DM", "ST"):
                found.add(line)
            elif line in ("D", "WB", "M", "AM"):
                found |= {name for side in match[2] or "" if (name := line + side.replace("Z", "C")) in _POSITIONS}
    return found


@cache
def _enum(bridge: Bridge, name: str) -> dict[int, str]:
    # Several names can share a number: the first one counts.
    return {number: key for key, number in reversed(bridge.get("/enums", [("types", name)])[name].items())}


def role(bridge: Bridge, value: int | None, in_possession: bool) -> str | None:
    """The game's English key for a role, e.g. "InsideFullBack". An unknown number is shown as such."""
    if not value:
        return None
    name = _enum(bridge, IN_POSSESSION_ROLES if in_possession else OUT_OF_POSSESSION_ROLES).get(value)
    return f"unknown ({value})" if name is None else name if in_possession else name.removeprefix("OP")


def names(bridge: Bridge, ids: list[int]) -> dict[int, str | None]:
    """The game's English keys for ids such as a team instruction's option."""
    if not ids:
        return {}
    found = bridge.get("/names", [("ids", ",".join(map(str, ids)))])
    return {number: found.get(str(number)) for number in ids}


def rating(value: float | None) -> float | None:
    """0 means no rated match yet. Cut, not rounded, to two decimals like the game's screens: 7.1999998 shows as 7.19."""
    return math.floor(value * 100) / 100 if value else None


def text(value: str | None) -> str | None:
    """A text without the game's markup (|b|...|/b| or <b>...</b>). A lone dash is its "nothing here"."""
    clean = re.sub(r"\|/?\w+\||</?\w+[^<>]*>", "", value or "").strip()
    return None if clean in ("", "–", "-") else clean


def date(value: str | None) -> str | None:
    """The game writes the year 1900 for "none"."""
    return None if not value or value.startswith("1900-") else value


def shown(value: dict[str, Any] | None) -> str | None:
    """What the game displays for a value that has a text, some of them with a hint of its own."""
    display = (value or {}).get("DisplayValue")
    return text(display.get("Text") if isinstance(display, dict) else display)
