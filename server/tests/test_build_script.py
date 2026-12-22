import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "build_plugin.py"
spec = importlib.util.spec_from_file_location("build_plugin", SCRIPT)
build_plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_plugin)


def test_finds_the_game_in_a_second_library(tmp_path):
    steam, external = tmp_path / "Steam", tmp_path / "External SSD"
    (steam / "steamapps").mkdir(parents=True)
    game = external / "steamapps" / "common" / "Football Manager 27"
    game.mkdir(parents=True)
    listed = str(external).replace("\\", "\\\\")
    (steam / "steamapps" / "libraryfolders.vdf").write_text(f'"libraryfolders" {{ "1" {{ "path"\t\t"{listed}" }} }}')
    assert build_plugin.find_game([tmp_path / "missing", steam]) == game


def test_no_game(tmp_path):
    assert build_plugin.find_game([tmp_path]) is None


@pytest.mark.parametrize("place", ["FM27-BepInEx/BepInEx", "BepInEx"])
def test_finds_bepinex_on_both_platforms(tmp_path, place):
    (tmp_path / place / "core").mkdir(parents=True)
    assert build_plugin.find_bepinex(tmp_path) == tmp_path / place
