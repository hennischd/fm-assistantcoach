"""Remembers the squad's attributes by game date, because the game itself offers no dated history of them.

The only thing the co-trainer writes: a file of its own in the user's folder, never anything of the game's.
"""

import json
import os
from pathlib import Path
from typing import Any

from .bridge import Bridge
from .condition import ATTRIBUTE_CONTEXTS, ATTRIBUTES, KEEPER_ATTRIBUTES
from .game import squad_rows, status

_GROUPS = ATTRIBUTES | {"goalkeeping": KEEPER_ATTRIBUTES["goalkeeping"]}


def folder() -> Path:
    return Path(os.environ.get("COTRAINER_DATA") or Path.home() / ".fm-cotrainer")


def record(bridge: Bridge) -> None:
    """Keeps today's attributes of everyone in the squad. A game date read twice is replaced, not added."""
    career = status(bridge)
    if not career.get("career_loaded") or not career.get("game_date"):
        return
    rows, _ = squad_rows(bridge, ["UniqueId", *_GROUPS.values()], ATTRIBUTE_CONTEXTS)
    players = {}
    for _, raw in rows:
        attributes = {
            f"{group}/{name}": value
            for group, path in _GROUPS.items() for item in raw.get(path) or [] for name, value in [_exact(item)] if value}
        if attributes:
            players[str(raw.get("UniqueId"))] = attributes
    if not players:
        return
    path = _file(career)
    snapshots = _load(path) | {career["game_date"][:10]: players}
    path.parent.mkdir(parents=True, exist_ok=True)
    # Written beside and swapped in, so that an interruption can't leave half a file.
    draft = path.with_suffix(f".{os.getpid()}.tmp")
    draft.write_text(json.dumps(snapshots, ensure_ascii=False), encoding="utf-8")
    draft.replace(path)


def player_changes(bridge: Bridge, player_id: int) -> dict[str, Any]:
    """What changed for a player between the days kept, newest first. A change happened by its date, not on it."""
    career = status(bridge)
    today = str(career.get("game_date"))[:10]
    # An older save may be loaded: what lies in its future hasn't happened there.
    days = [(day, players[str(player_id)]) for day, players in sorted(_load(_file(career)).items())
            if day <= today and str(player_id) in players]
    changes = [
        {"attribute": key.split("/", 1)[1], "group": key.split("/", 1)[0], "from": before[key], "to": value, "date": day}
        for (_, before), (day, after) in zip(days, days[1:]) for key, value in after.items() if before.get(key, value) != value]
    return {"since": days[0][0] if days else None, "changes": changes[::-1]}


def _exact(item: dict[str, Any]) -> tuple[str | None, int | None]:
    """An attribute's name and value; no value while the scouts only know a range."""
    shown = item.get("AttributeValues") or {}
    low, high = shown.get("AttributeMinValue"), shown.get("AttributeMaxValue")
    return (item.get("AttributeTypeInfo") or {}).get("Name"), low if low == high else None


def _file(career: dict[str, Any]) -> Path:
    """One file per manager and club, told apart by letters and digits alone, which every system takes as a file name."""
    name = "-".join("".join(c for c in str(career.get(key)) if c.isalnum()) for key in ("manager", "club"))
    return folder() / f"history-{name}.json"


def _load(path: Path) -> dict[str, dict[str, dict[str, int]]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
