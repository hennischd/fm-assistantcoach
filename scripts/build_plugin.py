#!/usr/bin/env python3
"""Builds the plugin against the local FM27 installation and copies it into BepInEx. Same script on macOS and Windows.

    python3 scripts/build_plugin.py                 finds the game through Steam
    python3 scripts/build_plugin.py --game "<dir>"  the folder holding fm.app or fm.exe
    python3 scripts/build_plugin.py --no-install    only builds
"""

from __future__ import annotations  # macOS ships Python 3.9

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

GAME = "Football Manager 27"
PROJECT = Path(__file__).resolve().parent.parent / "plugin" / "CoTrainer.Plugin"
DLL = "CoTrainer.Plugin.dll"
STEAM = [
    Path.home() / "Library/Application Support/Steam",
    Path("C:/Program Files (x86)/Steam"),
]
# Relative to the game folder: the macOS package brings its own folder, on Windows BepInEx sits beside fm.exe.
BEPINEX = ["FM27-BepInEx/BepInEx", "BepInEx"]


def registered_steam() -> list[Path]:
    """Where Steam says it is installed. On Windows people often put it on another drive."""
    if sys.platform != "win32":
        return []
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            return [Path(winreg.QueryValueEx(key, "SteamPath")[0])]
    except OSError:  # no Steam
        return []


def steam_libraries(steam: Path) -> list[Path]:
    """Steam's own folder and every other library it lists, e.g. on an external disk."""
    index = steam / "steamapps" / "libraryfolders.vdf"
    listed = re.findall(r'"path"\s+"([^"]+)"', index.read_text(encoding="utf-8")) if index.is_file() else []
    return [steam, *(Path(path.replace("\\\\", "\\")) for path in listed)]


def find_game(steam_folders: list[Path]) -> Path | None:
    for steam in steam_folders:
        for library in steam_libraries(steam):
            game = library / "steamapps" / "common" / GAME
            if game.is_dir():
                return game
    return None


def find_bepinex(game: Path) -> Path | None:
    return next((game / place for place in BEPINEX if (game / place / "core").is_dir()), None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, help=f"the {GAME} folder")
    parser.add_argument("--no-install", action="store_true", help="don't copy the plugin into BepInEx")
    args = parser.parse_args()

    game = args.game or find_game([*registered_steam(), *STEAM])
    if game is None or not game.is_dir():
        return fail(f"{GAME} not found. Pass its folder with --game.")
    bepinex = find_bepinex(game)
    if bepinex is None:
        return fail(f"No BepInEx in {game}. Install it first (README).")
    if not (bepinex / "interop" / "Il2Cppmscorlib.dll").is_file():
        return fail(f"{bepinex} has no interop assemblies yet. Start the game once with BepInEx, up to the main menu.")
    if shutil.which("dotnet") is None:
        return fail("The .NET SDK (8 or newer) is missing: https://dotnet.microsoft.com/download")

    build = subprocess.run(["dotnet", "build", str(PROJECT), "-c", "Release", f"-p:BepInExDir={bepinex}"])
    if build.returncode != 0:
        return build.returncode
    built = PROJECT / "bin" / "Release" / "net6.0" / DLL
    if args.no_install:
        print(f"Built {built}")
        return 0

    target = bepinex / "plugins" / "CoTrainer"
    target.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(built, target / DLL)
    except PermissionError:
        return fail(f"Can't write {target / DLL}. Close the game first.")
    print(f"Installed {target / DLL}. Restart the game to load it.")
    return 0


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
