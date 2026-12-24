"""The team instructions as the game's tactics screen shows them, so that advice can be followed there menu by menu.

menus.json has the menus in the screen's order with their options by the game's English keys; "*" stands for the key of
the middle option, which always ends in "None". The German wording was compared with the screen where "seen" is set. The
other options are our own translation, as are all English names of FM27."""

import json
from pathlib import Path
from typing import Any

_MENUS = json.loads(Path(__file__).with_name("menus.json").read_text(encoding="utf-8"))


def by_phase(instructions: dict[str, str | None]) -> dict[str, list[dict[str, Any]]]:
    """Both sides of the screen with every menu, what is set there and what else there is to choose.

    now is None where the game didn't answer. It is missing where the instructions don't hold the menu at all."""
    shown: dict[str, list[dict[str, Any]]] = {"in_possession": [], "out_of_possession": []}
    for menu in _MENUS:
        entry: dict[str, Any] = {"menu": _named(menu)}
        if menu["instruction"] in instructions:
            entry["now"] = _chosen(menu, instructions[menu["instruction"]])
        entry["options"] = [_named(option) for option in menu["options"]]
        shown[menu["phase"]].append(entry)
    return shown


def _named(entry: dict[str, Any]) -> dict[str, str]:
    return {"de": entry["de"], "en": entry["en"]}


def _chosen(menu: dict[str, Any], key: str | None) -> dict[str, str] | str | None:
    if key is None:
        return None
    wanted = {key, "*"} if key.endswith("None") else {key}
    # An option we don't know is passed on by the game's key.
    return next((_named(option) for option in menu["options"] if wanted & set(option["keys"])), key)
