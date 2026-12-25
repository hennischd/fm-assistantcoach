"""Remembers the squad's attributes by game date, because the game itself offers no dated history of them.

With course.py the only thing the co-trainer writes: files of its own in the user's folder, never anything of the game's.
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .bridge import Bridge
from .condition import ATTRIBUTE_CONTEXTS, ATTRIBUTE_PATHS, IS_KEEPER, attribute_groups
from .game import squad_rows, status


def folder() -> Path:
    return Path(os.environ.get("COTRAINER_DATA") or Path.home() / ".fm-cotrainer")


def record(bridge: Bridge) -> None:
    """Keeps today's attributes of everyone in the squad. A game date read twice is replaced, not added."""
    career = status(bridge)
    if not career.get("career_loaded") or not career.get("game_date"):
        return
    rows, _ = squad_rows(bridge, ["UniqueId", IS_KEEPER, *ATTRIBUTE_PATHS], ATTRIBUTE_CONTEXTS)
    players = {}
    for _, raw in rows:
        attributes = {
            f"{group}/{name}": value
            for group, path in attribute_groups(raw).items() for item in raw.get(path) or [] for name, value in [_exact(item)] if value}
        if attributes:
            players[str(raw.get("UniqueId"))] = attributes
    if not players:
        return
    path = file(career)
    store(path, load(path) | {career["game_date"][:10]: players})


def player_changes(bridge: Bridge, player_id: int) -> dict[str, Any]:
    """What changed for a player between the days kept, newest first. A change happened by its date, not on it."""
    career = status(bridge)
    today = str(career.get("game_date"))[:10]
    # An older save may be loaded: what lies in its future hasn't happened there.
    days = [(day, players[str(player_id)]) for day, players in sorted(load(file(career)).items())
            if day <= today and str(player_id) in players]
    changes = [
        {"attribute": key.split("/", 1)[1], "group": key.split("/", 1)[0], "from": before[key], "to": value, "date": day}
        for (_, before), (day, after) in zip(days, days[1:]) for key, value in after.items() if before.get(key, value) != value]
    return {"since": days[0][0] if days else None, "changes": changes[::-1]}


def season_changes(bridge: Bridge) -> dict[int, dict[str, Any]]:
    """By how many points each player's attributes rose or fell altogether, in this season and in the one before. A season
    begins on 1 July; since and until are the days really kept, which can lie later."""
    today, kept = _kept(bridge)
    if not today:
        return {}
    year = int(today[:4]) - (today[5:7] < "07")
    return {player_id: {
        "this_season": _between(days, f"{year}-07-01", today), "last_season": _between(days, f"{year - 1}-07-01", f"{year}-07-01"),
    } for player_id, days in kept.items()}


def recent_changes(bridge: Bridge, span: int) -> dict[int, dict[str, Any]]:
    """The same over about the last span days, with the days between the two really compared. Without two of them a player is missing."""
    today, kept = _kept(bridge)
    if not today:
        return {}
    start = (date.fromisoformat(today) - timedelta(days=span)).isoformat()
    return {player_id: found | {"days": days(found)}
            for player_id, entries in kept.items() if (found := _between(entries, start, today))}


def days(change: dict[str, Any]) -> int:
    """How many game days lie between the two days compared."""
    return (date.fromisoformat(change["until"]) - date.fromisoformat(change["since"])).days


def _kept(bridge: Bridge) -> tuple[str | None, dict[int, list[tuple[str, dict[str, int]]]]]:
    """The game's today, None if it names none, and every player's kept days up to it."""
    career = status(bridge)
    today = str(career.get("game_date"))[:10]
    if not today[:4].isdecimal():
        return None, {}
    kept: dict[int, list[tuple[str, dict[str, int]]]] = {}
    for day, players in sorted(load(file(career)).items()):
        if day <= today:
            for player_id, attributes in players.items():
                kept.setdefault(int(player_id), []).append((day, attributes))
    return today, kept


def _between(days: list[tuple[str, dict[str, int]]], start: str, end: str) -> dict[str, Any] | None:
    """None without two days to compare. The last day kept before the start tells best how a player began."""
    before = [entry for entry in days if entry[0] <= start][-1:]
    span = before + [entry for entry in days if start < entry[0] <= end]
    if len(span) < 2:
        return None
    (since, first), (until, last) = span[0], span[-1]
    return {"since": since, "until": until, "change": sum(value - first[key] for key, value in last.items() if key in first)}


def _exact(item: dict[str, Any]) -> tuple[str | None, int | None]:
    """An attribute's name and value; no value while the scouts only know a range."""
    shown = item.get("AttributeValues") or {}
    low, high = shown.get("AttributeMinValue"), shown.get("AttributeMaxValue")
    return (item.get("AttributeTypeInfo") or {}).get("Name"), low if low == high else None


def file(career: dict[str, Any], kind: str = "history") -> Path:
    """One file per manager and club, told apart by letters and digits alone, which every system takes as a file name."""
    name = "-".join("".join(c for c in str(career.get(key)) if c.isalnum()) for key in ("manager", "club"))
    return folder() / f"{kind}-{name}.json"


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def store(path: Path, content: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Written beside and swapped in, so that an interruption can't leave half a file.
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    draft.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    draft.replace(path)
