import importlib.util
import signal
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "mac" / "teststart.py"
spec = importlib.util.spec_from_file_location("teststart", SCRIPT)
teststart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(teststart)

CAREER = {"Name": "M", "Club.Name": "FC", "Team.Name": "FC", "CurrentGameDate": "1.1.2027"}


@pytest.fixture
def game(tmp_path, monkeypatch):
    """A running game from a test start, as far as the script can see. SIGTERM ends it."""
    world = {"pids": [7], "career": dict(CAREER), "started": "Mon", "busy": False, "signals": [], "listens": True}
    monkeypatch.setattr(teststart, "STATE", tmp_path / "state")
    monkeypatch.setattr(teststart, "SAVES", tmp_path)
    monkeypatch.setattr(teststart, "game_pids", lambda: world["pids"])
    monkeypatch.setattr(teststart, "started_at", lambda pid: world["started"])
    monkeypatch.setattr(teststart, "career", lambda: world["career"])
    monkeypatch.setattr(teststart, "somebody_at_the_game", lambda pid: world["busy"])

    def kill(pid, sent):
        world["signals"].append((pid, sent))
        world["pids"] = []

    def wait(seconds):
        # The plugin in the game looks for the request to quit.
        if world["listens"] and (tmp_path / "state/quit").is_file():
            (tmp_path / "state/quit").unlink()
            world["pids"] = []

    monkeypatch.setattr(teststart.os, "kill", kill)
    monkeypatch.setattr(teststart.time, "sleep", wait)
    (tmp_path / "a.fm").write_text("save")
    (tmp_path / "state").mkdir()
    teststart.keep(7, teststart.saves(), dict(CAREER))
    return world


def test_quits_its_own_unchanged_game(game):
    teststart.stop()
    assert game["pids"] == [] and game["signals"] == []


def test_ends_its_own_game_with_a_signal_if_it_does_not_listen(game, monkeypatch):
    game["listens"] = False
    monkeypatch.setattr(teststart, "QUIT_TIMEOUT", 0)
    teststart.stop()
    assert game["signals"] == [(7, signal.SIGTERM)]


def test_names_the_loaded_save(game, tmp_path):
    (tmp_path / "state/report").write_text("screen\tA\nconfirming\tWollen Sie das Spiel „Köln (v02)“ laden? | Ja\n", encoding="utf-8")
    assert teststart.loaded_save({"Köln.fm": [], "Köln (v02).fm": [], "Test.fm": []}) == "Köln (v02).fm"


def test_names_the_selected_save(game, tmp_path):
    (tmp_path / "state/report").write_text("screen\tA\nselected\tKöln (v02)\nloading\t\n", encoding="utf-8")
    assert teststart.loaded_save({"Köln.fm": [], "Köln (v02).fm": []}) == "Köln (v02).fm"


def test_remembers_the_save_to_load(game, tmp_path, monkeypatch):
    monkeypatch.setattr(teststart.sys, "argv", ["teststart.py", "status", "--save", "a"])
    assert teststart.wanted_save() == ""
    assert teststart.main() == 0
    assert teststart.wanted_save() == "a"


def test_takes_options_before_the_command(game, monkeypatch):
    ran = []
    monkeypatch.setattr(teststart, "run", lambda command, unchecked: ran.append((command, unchecked)) or 0)
    monkeypatch.setattr(teststart.sys, "argv", ["teststart.py", "run", "--save", "a", "--", "pytest", "--save", "--", "x"])
    assert teststart.main() == 0
    assert ran == [(["pytest", "--save", "--", "x"], False)] and teststart.wanted_save() == "a"


def test_does_not_remember_an_unknown_save(game, tmp_path, monkeypatch):
    monkeypatch.setattr(teststart.sys, "argv", ["teststart.py", "status", "--save", "b"])
    assert teststart.main() == 2
    assert teststart.wanted_save() == ""


@pytest.mark.parametrize("change", [
    {"career": CAREER | {"CurrentGameDate": "2.1.2027"}},
    {"career": None},
    {"started": "Tue"},
    {"pids": [8]},
    {"busy": True},
])
def test_leaves_a_game_open_that_somebody_uses(game, change):
    game.update(change)
    with pytest.raises(teststart.Refused):
        teststart.stop()
    assert game["signals"] == []


def test_leaves_the_game_open_after_a_save(game, tmp_path):
    (tmp_path / "a.fm").write_text("saved again")
    with pytest.raises(teststart.Refused):
        teststart.stop()
    assert game["signals"] == []


def test_does_not_start_beside_a_running_game(game):
    with pytest.raises(teststart.Refused, match="already running"):
        teststart.start()


def test_does_not_start_with_the_lock_off(game, tmp_path, monkeypatch):
    game["pids"] = []
    (tmp_path / "config").mkdir()
    (tmp_path / "config/fm.cotrainer.bridge.cfg").write_text("[Bridge]\nAllowUncheckedReads = true\n")
    (tmp_path / "plugins/CoTrainer.TestStart").mkdir(parents=True)
    (tmp_path / "plugins/CoTrainer.TestStart" / teststart.DLL).touch()
    monkeypatch.setattr(teststart, "bepinex", lambda: (tmp_path, tmp_path))
    with pytest.raises(teststart.Refused, match="AllowUncheckedReads"):
        teststart.start()


def test_asks_only_checked_reads(monkeypatch):
    from cotrainer.reads import unchecked
    asked = []
    monkeypatch.setattr(teststart, "ask", lambda query: asked.append(query) or dict(CAREER))
    assert teststart.career() == CAREER
    assert [unchecked(query) for query in asked] == [None, None]
