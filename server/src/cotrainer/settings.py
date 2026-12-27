"""What the user chose for the co-trainer as a whole, in a small file they may also edit by hand: settings.json."""

import json
from pathlib import Path
from typing import Any

from . import history

# Every setting with its possible values, the one that counts without a choice first.
CHOICES = {"open_in": ("window", "browser")}


def file() -> Path:
    return history.folder() / "settings.json"


def load() -> dict[str, str]:
    kept = _kept()
    return {name: kept[name] if kept.get(name) in values else values[0] for name, values in CHOICES.items()}


def save(name: str, value: str) -> None:
    history.store(file(), _kept() | {name: value})


def _kept() -> dict[str, Any]:
    """Also what this version doesn't know. A file spoilt by hand counts as empty, so that the co-trainer still starts."""
    try:
        kept = json.loads(file().read_text(encoding="utf-8-sig"))  # Notepad may put a byte order mark in front
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}
