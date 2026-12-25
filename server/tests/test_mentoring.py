"""Mentoring groups on a made-up squad, in the shape the game gave on 2026-12-22."""

import pytest

from cotrainer import mentoring

# name: age, personality, standing, social group, at the club, borrowed
SQUAD = {
    "Leader": (30, "Professionell", 9000, 0, True, False), "Balanced": (28, "Ausgewogen", 9000, 1, True, False),
    "Perfect": (25, "Perfectionist", 7500, 1, True, False), "Lazy": (27, "Lässig", 7500, 0, True, False),
    "Young": (19, "Ehrgeizig", 0, 0, True, False), "Other": (20, "Ausgewogen", 0, 1, True, False),
    "Lent": (18, "Ausgewogen", 0, 0, True, True), "Ready": (22, "Resolute", 0, 1, True, False),
    "Away": (20, "Ausgewogen", -1, None, False, True), "Odd": (21, "Etwas Neues", 0, 0, True, False)}
IDS = {name: number for number, name in enumerate(SQUAD, 1)}


@pytest.fixture
def present():
    return [[IDS["Balanced"], IDS["Lazy"], IDS["Young"]]]


@pytest.fixture
def squad(fake, present):
    bridge, answers, _ = fake

    def get(q):
        path = q["list"][0]
        if path == "Team.Players":
            found = [{
                "UniqueId": IDS[name], "Name": name, "Age": age, "Personality": personality, "HierarchyInfluenceCategory": standing,
                "SocialGroupCategory": social, "CanViewSocialGroup": here, "LoanContract.IsValid": loan, "MentoringEffect": 2,
            } for name, (age, personality, standing, social, here, loan) in SQUAD.items()]
        elif path == "Team.MentoringGroups":
            found = [{"Name": str(number), "IsValid": True} for number in range(1, len(present) + 1)]
        else:
            found = [{"UniqueId": number} for number in present[int(path[path.index("[") + 1])]]
        return 200, {"items": [{"source": {}, "values": values} for values in found]}

    answers["/get"] = get
    return bridge


def names(group):
    return {player["name"] for player in group["players"]}


def test_groups(squad):
    result = mentoring.groups(squad)
    assert {"Leader", "Young"} <= names(result["suggested"][0]) or {"Leader", "Young"} <= names(result["suggested"][1])
    everyone = [name for group in result["suggested"] for name in names(group)]
    assert len(everyone) == len(set(everyone))
    # A bad example never mentors, and someone away or without a known personality isn't placed.
    assert not {"Lazy", "Away", "Odd"} & set(everyone)
    assert result["score_suggested"] > 0 > result["score_present"]
    assert {"from": "Lazy", "to": "Young", "effect": "worse", "same_social_group": True} in result["present"][0]["influences"]
    assert (result["good_example_already"], result["unknown_personalities"]) == (["Ready"], ["Etwas Neues"])
    assert next(player for player in result["players"] if player["name"] == "Away")["standing"] is None


def test_a_player_is_in_one_group_only(squad, monkeypatch):
    # Enough mentors and young players for several groups that would all like the same leader.
    more = {f"Mentor {n}": (28, "Professionell", 7500, n % 2, True, False) for n in range(4)} | {
        f"Boy {n}": (18, "Ausgewogen", 0, n % 2, True, False) for n in range(6)}
    for number, (name, player) in enumerate(more.items(), 100):
        monkeypatch.setitem(SQUAD, name, player)
        monkeypatch.setitem(IDS, name, number)
    result = mentoring.groups(squad)
    everyone = [name for group in result["suggested"] for name in names(group)]
    assert len(result["suggested"]) == 4 and len(everyone) == len(set(everyone))


def test_who_leaves_a_present_group(squad, present):
    result = mentoring.groups(squad)
    assert result["present"][0]["must_leave"] == ["Young"]
    now = {player["name"]: player["group_now"] for group in result["suggested"] for player in group["players"]}
    assert now["Young"] == "1" and now["Leader"] is None
    # Once the user has set the suggestions up, nobody has to move any more.
    present[:] = [[player["id"] for player in group["players"]] for group in result["suggested"]]
    result = mentoring.groups(squad)
    assert all(group["exists"] for group in result["suggested"])
    assert all(group["must_leave"] == [] for group in result["present"])


def test_limits(squad):
    assert mentoring.groups(squad, max_groups=0)["suggested"] == []
    only_own = mentoring.groups(squad, include_borrowed=False)["suggested"]
    assert all("Lent" not in names(group) for group in only_own)


def test_pull_by_standing_and_social_group():
    mentor, young = {"standing_value": 7500, "example": 5, "social_value": 0}, {"standing_value": 0, "example": 2, "social_value": 0}
    assert mentoring._gain(mentor, young) == 2
    assert mentoring._gain(mentor | {"social_value": 1}, young) == 1
    assert mentoring._gain(mentor | {"social_value": 1, "standing_value": 9000}, young) == 3
