"""Which changes of the game's updates touch the user's tactic.

What changed comes from Sports Interactive's change lists, in our own words. Which tactics it touches and what to look at
is our reading of them, so the result keeps the two apart. The texts are shown to the user, hence German."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from . import game, tactics
from .bridge import Bridge

_FORUM = "https://community.sports-interactive.com/forums/topic"
# Every update looked at, also those that leave tactics alone. Add new ones here and their changes below.
VERSIONS = {
    "27.1.0": {"date": "2026-11-17", "source": f"{_FORUM}/613284-fm27-update-2710-changelist/"},
    "27.1.1": {"date": "2026-11-24", "source": "https://fmtweak.com/fm27-update-27-1-patch-notes/"},
    "27.2.0": {"date": "2026-12-09", "source": f"{_FORUM}/613834-fm27-update-2720-official-patch-notes/"},
    "27.2.1": {"date": "2026-12-15", "source": f"{_FORUM}/614008-fm27-update-2721-changelist/"},
}

Tactic = dict[str, Any]


@dataclass(frozen=True)
class Change:
    version: str
    change: str
    # What in the tactic it touches; nothing if it doesn't.
    touches: Callable[[Tactic], list[str]]
    check: str
    # "helps": probably good for this tactic. "check": may need an adjustment.
    effect: str = "check"


def _places(phase: str, *positions: str) -> Callable[[Tactic], list[str]]:
    """The players on these positions, left or right of the centre alike."""
    return lambda tactic: [
        _player(slot, phase) for slot in tactic["lineup"] if (slot[f"position_{phase}"] or "").split(" ")[0] in positions]


def _roles(phase: str, *names: str) -> Callable[[Tactic], list[str]]:
    return lambda tactic: [_player(slot, phase) for slot in tactic["lineup"] if slot[f"role_{phase}"] in names]


def _player(slot: dict[str, Any], phase: str) -> str:
    # With the position only: roles are the game's English keys, and the change's text names the role already.
    return f"{slot['name'] or 'Unbesetzt'} ({slot[f'position_{phase}']})"


def _instructed(label: str, field: str, *words: str) -> Callable[[Tactic], list[str]]:
    """An instruction whose key holds one of the words, e.g. "Higher" in "HigherDefensiveLine"."""
    def touches(tactic: Tactic) -> list[str]:
        option = tactic["team_instructions"].get(field) or ""
        return [label] if any(word in option for word in words) else []
    return touches


def _any_of(*parts: Callable[[Tactic], list[str]]) -> Callable[[Tactic], list[str]]:
    return lambda tactic: [text for part in parts for text in part(tactic)]


def _all_of(*parts: Callable[[Tactic], list[str]]) -> Callable[[Tactic], list[str]]:
    def touches(tactic: Tactic) -> list[str]:
        found = [part(tactic) for part in parts]
        return [text for texts in found for text in texts] if all(found) else []
    return touches


def _back_three(tactic: Tactic) -> list[str]:
    centre_backs = _places("out_of_possession", "DC")(tactic)
    return centre_backs if len(centre_backs) >= 3 else []


_HIGH_LINE = _instructed("Hohe Abwehrlinie", "defensive_line", "Higher")
_HIGH_PRESS = _any_of(
    _instructed("Intensives Pressing", "pressing", "Higher"),
    _instructed("Hohe Pressinglinie", "line_of_engagement", "Higher"),
    _instructed("Gegenpressing nach Ballverlust", "defensive_transition", "Counterpress"))
_SHORT_PASSING = _instructed("Kurzes Passspiel", "passing", "Shorter")

CHANGES = [
    Change("27.1.0", "Entscheidungen und Intensität beim Pressing wurden mehrfach angepasst, auch auf den Außen.", _HIGH_PRESS,
           "Vergleiche gegnerische Abschlüsse und die Kondition nach dem Spiel mit früheren Partien."),
    Change("27.1.0", "Der letzte Verteidiger rückt nicht mehr so weit auf.", _HIGH_LINE,
           "Achte auf Lücken zwischen Abwehr und Mittelfeld, wenn du weit vorne verteidigst."),
    Change("27.1.0", "Haltende Außenverteidiger pressen aggressiver.", _roles("out_of_possession", "HoldingFullBack"),
           "Prüfe, ob hinter ihnen noch jemand absichert."),
    Change("27.1.0", "Offensive Mittelfeldspieler im Zentrum weichen mit Ball weiter nach außen aus.", _places("in_possession", "AMC"),
           "Prüfe, ob sie einem Flügelspieler den Raum nehmen und das Zentrum besetzt bleibt."),
    Change("27.1.0", "Wie oft äußere Mittelfeldspieler ohne Ball einrücken, wurde angepasst.", _places("out_of_possession", "ML", "MR"),
           "Achte darauf, ob deine Außenverteidiger auf dem Flügel Hilfe bekommen."),
    Change("27.1.0", "Kurze Pässe und Pässe ohne Gegnerdruck kommen genauer an.", _SHORT_PASSING,
           "Hier musst du nichts ändern.", "helps"),
    Change("27.1.0", "Beim Umschalten nach vorn treffen Spieler bessere Pass- und Dribbelentscheidungen.",
           _instructed("Konter nach Ballgewinn", "attacking_transition", "Counter"), "Hier musst du nichts ändern.", "helps"),
    Change("27.2.0", "Defensive Mittelfeldspieler rücken bei Angriffen nicht mehr so weit auf.", _places("in_possession", "DM"),
           "Prüfe, ob genug andere Spieler in den Strafraum nachrücken."),
    Change("27.2.0", "Außenverteidiger stehen bei gegnerischen Kontern nicht mehr deutlich tiefer als die übrige Abwehr.",
           _all_of(_HIGH_LINE, _places("out_of_possession", "DL", "DR", "WBL", "WBR")),
           "Bei hoher Linie fehlt damit eine Absicherung in der Tiefe. Achte auf schnelle Gegenspieler außen."),
    Change("27.2.0", "Innenverteidiger rücken nicht mehr zu früh auf die Außen heraus.", _back_three,
           "Bei drei Innenverteidigern müssen die Flügelspieler außen öfter allein verteidigen."),
    Change("27.2.0", "Teams stehen bei gegnerischen Abstößen besser, und Torhüter spielen im eigenen Strafraum weniger riskante Pässe.",
           _all_of(_SHORT_PASSING, _roles("in_possession", "BallPlayingGoalkeeper")),
           "Prüfe, ob dein Spielaufbau vom Torwart aus noch gelingt oder öfter lang wird."),
    Change("27.2.0", "Flügelspieler laufen besser zum langen Pfosten und hinter die Abwehr.",
           _places("in_possession", "AML", "AMR", "ML", "MR"), "Hier musst du nichts ändern.", "helps"),
    Change("27.2.0", "Beim einrückenden Flügelverteidiger sind einige Spieleranweisungen nicht mehr gesperrt.",
           _roles("in_possession", "InsideWingBack"), "Du kannst seine Spieleranweisungen jetzt genauer einstellen."),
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
            {"version": change.version, "effect": change.effect, "change": change.change, "touches": touched, "check": change.check}
            for change, touched in found if touched],
    }
    return result | ({"unanswered": tactic["unanswered"]} if "unanswered" in tactic else {})


def _number(version: str | None) -> tuple[int, ...]:
    """"27.2.1" as (27, 2, 1), without a build number behind it. Empty, so before every version, if there is none."""
    parts = (version or "").split(".")[:3]
    digits = ["".join(char for char in part if char.isdigit()) for part in parts]
    return tuple(map(int, digits)) if len(digits) >= 2 and all(digits) else ()
