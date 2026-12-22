"""The patch check on a made-up tactic; the game isn't involved."""

import pytest

from cotrainer import game, patches, tactics

SLOTS = [("GK", "BallPlayingGoalkeeper", "GK", "SweeperKeeper"), ("DL", "InsideWingBack", "DL", "FullBack"),
         ("DC (left)", "CentreBack", "DC (left)", "CentreBack"), ("DC (right)", "CentreBack", "DC (right)", "CentreBack"),
         ("DM", "DefensiveMidfielder", "DM", "DefensiveMidfielder"), ("AMR", "InsideWinger", "MR", "WideMidfielder")]


@pytest.fixture
def check(monkeypatch):
    def run(version="27.2.1", since=None, slots=SLOTS, **instructions):
        names = ("position_in_possession", "role_in_possession", "position_out_of_possession", "role_out_of_possession")
        lineup = [{"name": f"P{number}", **dict(zip(names, slot, strict=True))} for number, slot in enumerate(slots)]
        monkeypatch.setattr(game, "status", lambda bridge: {"gameVersion": version})
        monkeypatch.setattr(tactics, "managed_tactic", lambda bridge: {
            "name": "T", "team_instructions": instructions, "lineup": lineup})
        return patches.patch_check(None, since)
    return run


def touched(result):
    return {change["code"]: change["touches"] for change in result["changes"]}


def test_names_what_a_change_touches(check):
    found = touched(check(defensive_line="HigherDefensiveLine"))
    assert found["dm_deeper"] == [{"name": "P4", "position": "DM"}]
    assert found["full_backs_level"] == [{"instruction": "high_line"}, {"name": "P1", "position": "DL"}]
    assert found["inside_wing_back"] == [{"name": "P1", "position": "DL"}]
    # Two centre backs only, and no central attacking midfielder.
    assert not {"centre_backs_stay", "amc_wider"} & found.keys()


def test_full_backs_matter_only_with_a_high_line(check):
    assert "full_backs_level" not in touched(check(defensive_line="LowerDefensiveLine"))
    assert "full_backs_level" not in touched(check(defensive_line=None))


def test_only_updates_since_and_up_to_the_running_version(check):
    assert {change["version"] for change in check(pressing="PressingIntensityHigher")["changes"]} == {"27.1.0", "27.2.0"}
    assert {change["version"] for change in check(since="27.1.1")["changes"]} == {"27.2.0"}
    assert [item["version"] for item in check(version="27.1.1")["checked"]] == ["27.1.1", "27.1.0"]
    assert check(since="27.2.1")["changes"] == []


@pytest.mark.parametrize(("version", "newer"), [
    ("27.2.1", False), ("27.2.1+build.4", False), ("27.2.1.2200", False), ("27.3.0", True), (None, False)])
def test_says_when_an_update_is_unknown(check, version, newer):
    assert check(version=version)["newer_than_known"] is newer


def test_every_change_belongs_to_a_known_update():
    assert {change.version for change in patches.CHANGES} <= patches.VERSIONS.keys()
    assert {change.effect for change in patches.CHANGES} == {"check", "helps"}


def test_every_change_has_its_texts_in_every_language(check):
    codes = [change.code for change in patches.CHANGES]
    assert len(codes) == len(set(codes))
    for texts in patches.TEXTS.values():
        assert texts.keys() == set(codes)
        assert all(text["change"] and text["check"] for text in texts.values())
    first = check()["changes"][0]
    assert first["change"].keys() == first["check"].keys() == patches.TEXTS.keys() == {"de", "en"}
