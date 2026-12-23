"""The version stands in the server, the plugin in the game and the list of changes."""

import re
from pathlib import Path

from cotrainer import PLUGIN_VERSION, TESTED_GAME, __version__, patches

ROOT = Path(__file__).resolve().parents[2]


def test_plugin_has_the_version_the_page_asks_for():
    plugin = (ROOT / "plugin/CoTrainer.Plugin/Plugin.cs").read_text(encoding="utf-8")
    assert re.findall(r'string Version = "([^"]+)"', plugin) == [PLUGIN_VERSION]


def test_changes_are_listed_for_this_version():
    listed = re.findall(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    assert listed[0] == __version__


def test_knows_the_patches_of_the_tested_game():
    assert TESTED_GAME in patches.VERSIONS
