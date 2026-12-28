#!/usr/bin/env python3
"""Starts FM27 for tests on the Mac, loads a save, runs tests against it and quits again. For development only.

    python3 scripts/mac/teststart.py install          builds the plugin that loads the save (game closed; needed once per game update)
    python3 scripts/mac/teststart.py run -- <command>  start, command, check that nothing changed, quit
    python3 scripts/mac/teststart.py start | check | stop | status   the same in single steps

It loads the save named by --save, which is remembered, otherwise the one the game calls the last.

It never saves and never takes over a game somebody else started. It quits only its own one, and only if nobody has played
or saved since. If in doubt the game stays open.
"""

from __future__ import annotations  # macOS ships Python 3.9

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build_plugin  # noqa: E402

HOME = Path.home()
SAVES = HOME / "Library/Application Support/Sports Interactive/Football Manager 27/games"
STATE = HOME / ".fm-cotrainer/teststart"  # Plugin.cs of CoTrainer.TestStart uses the same folder
PROJECT = ROOT / "plugin/CoTrainer.TestStart"
DLL = "CoTrainer.TestStart.dll"
BRIDGE = "http://localhost:5127"
PROCESS = r"fm\.app/Contents/MacOS/Football Manager 27"

START_TIMEOUT = 8 * 60
QUIT_TIMEOUT = 45


class Refused(Exception):
    """A reason not to go on. Nothing was done to the game."""


def game_pids() -> list[int]:
    found = subprocess.run(["pgrep", "-f", PROCESS], capture_output=True, text=True).stdout.split()
    # Steam's launch script has the same path among its arguments, so look at the program itself.
    return [int(pid) for pid in found if ps(int(pid), "comm").endswith("/Football Manager 27")]


def ps(pid: int, what: str) -> str:
    return subprocess.run(["ps", "-o", f"{what}=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()


def started_at(pid: int) -> str:
    """Tells a process from a later one with the same number."""
    return ps(pid, "lstart")


def somebody_at_the_game(pid: int) -> bool:
    """Whether the game is in front and the mouse or keyboard was used within the last minute."""
    front = subprocess.run("lsappinfo info -only pid $(lsappinfo front)", shell=True, capture_output=True, text=True).stdout
    idle = subprocess.run(["ioreg", "-c", "IOHIDSystem", "-d", "4"], capture_output=True, text=True).stdout
    nanoseconds = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', idle)
    return re.search(rf"\b{pid}\b", front) is not None and (nanoseconds is None or int(nanoseconds[1]) < 60e9)


def saves() -> dict[str, list[int]]:
    return {save.name: [save.stat().st_size, save.stat().st_mtime_ns] for save in sorted(SAVES.glob("*.fm"))}


def career() -> dict | None:
    """What identifies the loaded career, through checked reads only. None while no career is loaded."""
    try:
        human = ask([("root", "Human"), ("contexts", "true"), ("props", "Name,Club.Name,Team.Name")])
        date = ask([("root", "game"), ("contexts", "true"), ("props", "CurrentGameDate")])
    except (OSError, ValueError, KeyError):
        return None
    if not human.get("Club.Name"):
        return None
    return human | date


def ask(query: list[tuple[str, str]]) -> dict:
    url = f"{BRIDGE}/get?{urllib.parse.urlencode(query)}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=30) as response:
        return json.load(response)["values"]


def bepinex() -> tuple[Path, Path]:
    game = build_plugin.find_game(build_plugin.STEAM)
    found = game and build_plugin.find_bepinex(game)
    if not found:
        raise Refused("FM27 or its BepInEx not found.")
    return game, found


def lock_is_off(folder: Path) -> bool:
    config = folder / "config/fm.cotrainer.bridge.cfg"
    return config.is_file() and re.search(r"^AllowUncheckedReads\s*=\s*true", config.read_text(), re.M | re.I) is not None


def install() -> None:
    if game_pids():
        raise Refused("FM27 is running. The plugin can only be installed while it is closed.")
    _, folder = bepinex()
    dotnet = shutil.which("dotnet") or str(ROOT.parent / "tools/dotnet/dotnet")
    subprocess.run([dotnet, "build", str(PROJECT), "-c", "Release", f"-p:BepInExDir={folder}"], check=True)
    target = folder / "plugins/CoTrainer.TestStart"
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROJECT / "bin/Release/net6.0" / DLL, target / DLL)
    print(f"Installed {target / DLL}")


def start(allow_unchecked: bool = False) -> None:
    if game_pids():
        raise Refused("FM27 is already running. Its user may be playing.")
    game, folder = bepinex()
    if not (folder / "plugins/CoTrainer.TestStart" / DLL).is_file():
        raise Refused("The test start plugin is missing. Run: teststart.py install")
    if lock_is_off(folder) and not allow_unchecked:
        raise Refused("AllowUncheckedReads is on. That needs the user's consent for this very test, then pass --unchecked.")
    manifests = game.parents[1].glob("appmanifest_*.acf")
    app = next((m.stem.split("_")[1] for m in manifests if f'"{build_plugin.GAME}"' in m.read_text(errors="replace")), None)
    if app is None:
        raise Refused("Steam doesn't list FM27.")

    before = saves()
    if not before:
        raise Refused(f"No saves in {SAVES}.")
    wanted = wanted_save()
    refuse_unknown(wanted)
    STATE.mkdir(parents=True, exist_ok=True)
    for old in ("report", "session.json", "quit"):
        (STATE / old).unlink(missing_ok=True)
    (STATE / "request").write_text(wanted, encoding="utf-8")
    subprocess.run(["open", f"steam://rungameid/{app}"], check=True)

    try:
        pid = wait_for_game()
        # From here on "stop" may close it, also if the save never loads.
        keep(pid, before, None)
        wait_for_career()
    finally:
        # Never leave it for a start of the user's.
        (STATE / "request").unlink(missing_ok=True)
    time.sleep(5)
    loaded = career()
    keep(pid, before, loaded)
    print(json.dumps({"career": loaded, "save": loaded_save(before)}, ensure_ascii=False))
    check()


def wanted_save() -> str:
    """The name of the save to load, without ".fm". Empty for the one the game calls the last."""
    file = STATE / "save"
    return file.read_text(encoding="utf-8").strip() if file.is_file() else ""


def refuse_unknown(wanted: str) -> None:
    if wanted and f"{wanted}.fm" not in (known := saves()):
        raise Refused(f"There is no save called {wanted}, only: {', '.join(Path(name).stem for name in known)}")


def loaded_save(files: dict) -> str | None:
    """The save the game showed before loading. What it calls the last one isn't always the newest file."""
    lines = (STATE / "report").read_text(encoding="utf-8").splitlines()
    shown = next((line for line in lines if line.startswith(("confirming", "selected"))), "")
    named = [name for name in files if Path(name).stem in shown]
    return max(named, key=len, default=None)


def keep(pid: int, before: dict, loaded: dict | None) -> None:
    kept = {"pid": pid, "started": started_at(pid), "saves": before, "career": loaded}
    (STATE / "session.json").write_text(json.dumps(kept, ensure_ascii=False, indent=1))


def wait_for_game() -> int:
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        # The plugin's first line proves that this start took our request, so it isn't one of the user's.
        if (STATE / "report").is_file() and (pids := game_pids()):
            return pids[0]
        time.sleep(1)
    raise RuntimeError("FM27 didn't start, or without the test start plugin.")


def wait_for_career() -> None:
    deadline = time.monotonic() + START_TIMEOUT
    shown = 0
    while time.monotonic() < deadline:
        time.sleep(2)
        report = STATE / "report"
        lines = report.read_text(encoding="utf-8").splitlines() if report.is_file() else []
        for line in lines[shown:]:
            print(line, flush=True)
        shown = len(lines)
        if lines and lines[-1].startswith("failed"):
            raise RuntimeError("The save couldn't be loaded. FM27 stays open at that screen.")
        if not game_pids():
            raise RuntimeError("FM27 has ended while loading.")
        if lines and lines[-1].startswith("loading") and career():
            return
    raise RuntimeError("No career after 8 minutes. FM27 stays as it is.")


def session() -> dict:
    file = STATE / "session.json"
    if not file.is_file():
        raise Refused("There is no test start to look at.")
    kept = json.loads(file.read_text())
    if kept["pid"] not in game_pids() or started_at(kept["pid"]) != kept["started"]:
        raise Refused("The running game, if any, is not the one from the test start.")
    return kept


def check() -> None:
    """Fails if manager, club, team, date or any save differ from right after loading."""
    kept = session()
    problems = []
    if (now := career()) != kept["career"]:
        problems.append(f"career was {kept['career']}, is {now}")
    if saves() != kept["saves"]:
        problems.append("saves changed on disk")
    if problems:
        raise RuntimeError("Something changed: " + "; ".join(problems))
    print("Unchanged: career, team, date and saves.")


def stop() -> None:
    kept = session()
    try:
        check()
    except RuntimeError as error:
        raise Refused(f"{error}. FM27 stays open, somebody may have played.") from error
    if kept["career"] and somebody_at_the_game(kept["pid"]):
        raise Refused("Somebody is using FM27 right now. It stays open.")
    # The game's own way to quit without saving. The signal is for a game that got stuck; never a forced kill.
    (STATE / "quit").touch()
    if not has_ended(kept["pid"]):
        (STATE / "quit").unlink(missing_ok=True)
        print("Ending FM27 with a signal, macOS may report a crash.")
        os.kill(kept["pid"], signal.SIGTERM)
        if not has_ended(kept["pid"]):
            raise RuntimeError("FM27 doesn't quit. It stays open.")
    (STATE / "session.json").unlink()
    if saves() != kept["saves"]:
        raise RuntimeError("FM27 has quit, but the saves differ from before.")
    print("FM27 has quit, all saves are unchanged.")


def has_ended(pid: int) -> bool:
    deadline = time.monotonic() + QUIT_TIMEOUT
    while pid in game_pids():
        if time.monotonic() > deadline:
            return False
        time.sleep(1)
    return True


def run(command: list[str], allow_unchecked: bool) -> int:
    start(allow_unchecked)
    result = subprocess.run(command, cwd=ROOT).returncode
    print(f"The command ended with {result}.")
    stop()
    return result


def status() -> None:
    pids = game_pids()
    try:
        own = bool(session())
    except Refused:
        own = False
    print(json.dumps({"running": bool(pids), "own_start": own, "career": career() if pids else None}, ensure_ascii=False))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["install", "run", "start", "check", "stop", "status"])
    parser.add_argument("--unchecked", action="store_true", help="start although the plugin's lock is off")
    parser.add_argument("--save", help="the save to load, by its name without .fm, now and from now on; empty for the last one")
    # Split by hand: Python 3.9 doesn't take options between "run" and "--".
    given = sys.argv[1:]
    end = given.index("--") if "--" in given else len(given)
    command = given[end + 1:]
    args = parser.parse_args(given[:end])
    if (args.what == "run") != bool(command):
        parser.error("run needs a command after --, the others take none")
    try:
        if args.save is not None:
            refuse_unknown(args.save)
            STATE.mkdir(parents=True, exist_ok=True)
            (STATE / "save").write_text(args.save, encoding="utf-8")
        if args.what == "run":
            return run(command, args.unchecked)
        if args.what == "start":
            start(args.unchecked)
        else:
            {"install": install, "check": check, "stop": stop, "status": status}[args.what]()
    except Refused as reason:
        print(f"Not done: {reason}", file=sys.stderr)
        return 2
    except RuntimeError as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
