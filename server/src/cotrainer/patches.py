"""Which changes of the game's updates touch the user's tactic.

What changed comes from Sports Interactive's change lists, in our own words. Which tactics it touches and what to look at
is our reading of them, so the result keeps the two apart. The texts per language are in patches.json."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import game, tactics
from .bridge import Bridge

_FORUM = "https://community.sports-interactive.com/forums/topic"
# Every update looked at, also those that leave tactics alone. Add new ones here, their changes below and the texts to
# patches.json: language -> code -> {"change": what was announced, "check": our reading}.
VERSIONS = {
    "27.1.0": {"date": "2026-11-17", "source": f"{_FORUM}/613284-fm27-update-2710-changelist/"},
    "27.1.1": {"date": "2026-11-24", "source": "https://fmtweak.com/fm27-update-27-1-patch-notes/"},
    "27.2.0": {"date": "2026-12-09", "source": f"{_FORUM}/613834-fm27-update-2720-official-patch-notes/"},
    "27.2.1": {"date": "2026-12-15", "source": f"{_FORUM}/614008-fm27-update-2721-changelist/"},
}

TEXTS = json.loads(Path(__file__).with_name("patches.json").read_text(encoding="utf-8"))

Tactic = dict[str, Any]
# A player with "name" and "position", or an "instruction" of the team.
Touched = dict[str, str | None]


@dataclass(frozen=True)
class Change:
    version: str
    code: str
    # What in the tactic it touches; nothing if it doesn't.
    touches: Callable[[Tactic], list[Touched]]
    # "helps": probably good for this tactic. "check": may need an adjustment.
    effect: str = "check"


def _places(phase: str, *positions: str) -> Callable[[Tactic], list[Touched]]:
    """The players on these positions, left or right of the centre alike."""
    return lambda tactic: [
        _player(slot, phase) for slot in tactic["lineup"] if (slot[f"position_{phase}"] or "").split(" ")[0] in positions]


def _roles(phase: str, *names: str) -> Callable[[Tactic], list[Touched]]:
    return lambda tactic: [_player(slot, phase) for slot in tactic["lineup"] if slot[f"role_{phase}"] in names]


def _player(slot: dict[str, Any], phase: str) -> Touched:
    # Without the role: it's the game's English key, and the change's text names it already.
    return {"name": slot["name"], "position": slot[f"position_{phase}"]}


def _instructed(code: str, field: str, *words: str) -> Callable[[Tactic], list[Touched]]:
    """An instruction whose key holds one of the words, e.g. "Higher" in "HigherDefensiveLine"."""
    def touches(tactic: Tactic) -> list[Touched]:
        option = tactic["team_instructions"].get(field) or ""
        return [{"instruction": code}] if any(word in option for word in words) else []
    return touches


def _any_of(*parts: Callable[[Tactic], list[Touched]]) -> Callable[[Tactic], list[Touched]]:
    return lambda tactic: [item for part in parts for item in part(tactic)]


def _all_of(*parts: Callable[[Tactic], list[Touched]]) -> Callable[[Tactic], list[Touched]]:
    def touches(tactic: Tactic) -> list[Touched]:
        found = [part(tactic) for part in parts]
        return [item for items in found for item in items] if all(found) else []
    return touches


def _back_three(tactic: Tactic) -> list[Touched]:
    centre_backs = _places("out_of_possession", "DC")(tactic)
    return centre_backs if len(centre_backs) >= 3 else []


_HIGH_LINE = _instructed("high_line", "defensive_line", "Higher")
_HIGH_PRESS = _any_of(
    _instructed("intense_pressing", "pressing", "Higher"),
    _instructed("high_engagement", "line_of_engagement", "Higher"),
    _instructed("counterpress", "defensive_transition", "Counterpress"))
_SHORT_PASSING = _instructed("short_passing", "passing", "Shorter")

CHANGES = [
    Change("27.1.0", "pressing", _HIGH_PRESS),
    Change("27.1.0", "last_defender", _HIGH_LINE),
    Change("27.1.0", "holding_full_back", _roles("out_of_possession", "HoldingFullBack")),
    Change("27.1.0", "amc_wider", _places("in_possession", "AMC")),
    Change("27.1.0", "wide_midfielder_narrow", _places("out_of_possession", "ML", "MR")),
    Change("27.1.0", "short_passes", _SHORT_PASSING, "helps"),
    Change("27.1.0", "counter_decisions",
           _instructed("counter", "attacking_transition", "Counter"), "helps"),
    Change("27.2.0", "dm_deeper", _places("in_possession", "DM")),
    Change("27.2.0", "full_backs_level",
           _all_of(_HIGH_LINE, _places("out_of_possession", "DL", "DR", "WBL", "WBR"))),
    Change("27.2.0", "centre_backs_stay", _back_three),
    Change("27.2.0", "goal_kicks",
           _all_of(_SHORT_PASSING, _roles("in_possession", "BallPlayingGoalkeeper"))),
    Change("27.2.0", "far_post_runs",
           _places("in_possession", "AML", "AMR", "ML", "MR"), "helps"),
    Change("27.2.0", "inside_wing_back",
           _roles("in_possession", "InsideWingBack")),
]


def patch_check(bridge: Bridge, since: str | None = None) -> dict[str, Any]:
    """The changes that touch the current tactic, newest first. since is the last version it worked on."""
    version = game.status(bridge).get("gameVersion")
    tactic = tactics.managed_tactic(bridge)
    running, start = _number(version), _number(since)
    # An update that isn't installed yet doesn't touch anything.
    checked = [name for name in VERSIONS if _number(name) > start and (not running or _number(name) <= running)]
    found = [(change, change.touches(tactic)) for change in reversed(CHANGES) if change.version in checked]
    result = {
        "game_version": version,
        "tactic": tactic["name"],
        "checked": [{"version": name, **VERSIONS[name]} for name in reversed(checked)],
        # True after an update nobody has looked at here yet: no findings then don't mean no changes.
        "newer_than_known": running > max(map(_number, VERSIONS)),
        "changes": [
            {"version": change.version, "effect": change.effect, "code": change.code, "touches": touched,
             **{part: {language: texts[change.code][part] for language, texts in TEXTS.items()} for part in ("change", "check")}}
            for change, touched in found if touched],
    }
    return result | ({"unanswered": tactic["unanswered"]} if "unanswered" in tactic else {})


def _number(version: str | None) -> tuple[int, ...]:
    """"27.2.1" as (27, 2, 1), without a build number behind it. Empty, so before every version, if there is none."""
    parts = (version or "").split(".")[:3]
    digits = ["".join(char for char in part if char.isdigit()) for part in parts]
    return tuple(map(int, digits)) if len(digits) >= 2 and all(digits) else ()
