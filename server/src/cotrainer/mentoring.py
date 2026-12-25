"""Who could mentor whom. The game shows personality, standing in the squad and social groups; what they are worth to a young
player is the co-trainer's own rule of thumb. Nothing hidden is read, and the user sets up the groups in the game."""

from itertools import combinations, permutations
from typing import Any

from . import values
from .bridge import Bridge

# What a player can learn from each personality, or still has to: 5 is a professional and determined example, 0 a bad one. By the
# professionalism and determination that fm.zweierkette.de/handbuch/persoenlichkeit names for each. The game gives personalities
# only as text, so German and English are known here.
_PERSONALITIES = {
    5: ("Musterprofi", "Model Professional", "Modellbürger", "Model Citizen", "Perfektionist", "Perfectionist", "Professionell", "Professional",
        "Konsequent", "Resolute"),
    4: ("Relativ professionell", "Fairly Professional", "Erfolgshungrig", "Driven", "Zielstrebig", "Determined", "Belastbar", "Resilient",
        "Willensstark", "Iron Willed", "Natürliche Autorität", "Born Leader"),
    3: ("Relativ zielstrebig", "Fairly Determined", "Energisch", "Spirited"),
    2: ("Ausgewogen", "Balanced", "Ehrgeizig", "Ambitious", "Relativ ehrgeizig", "Fairly Ambitious", "Sehr ehrgeizig", "Very Ambitious", "Unbeschwert",
        "Light-Hearted", "Frohnatur", "Jovial", "Führungspersönlichkeit", "Leader", "Charismatischer Führer", "Charismatic Leader"),
    1: ("Ehrlich", "Honest", "Fair", "Sporting", "Relativ fair", "Fairly Sporting", "Realist", "Loyal", "Relativ loyal", "Fairly Loyal", "Sehr loyal",
        "Very Loyal", "Hingebungsvoll", "Devoted", "Opportunist", "Fickle", "Söldner", "Mercenary"),
    0: ("Lässig", "Casual", "Nachlässig", "Slack", "Rückgratlos", "Spineless", "Schnell entmutigt", "Easily Discouraged", "Temperamentvoll",
        "Temperamental", "Unentschlossen", "Low Determination", "Geringes Selbstvertrauen", "Low Self Belief", "Low Self-Belief", "Ohne Ehrgeiz",
        "Unambitious", "Unsportlich", "Unsporting"),
}
_EXAMPLE = {name.casefold(): level for level, names in _PERSONALITIES.items() for name in names}
# The game's numbers for the standing in the squad and the social groups.
_STANDING = {0: "other", 6000: "influential", 7500: "highly influential", 9000: "team leader"}
_SOCIAL = {0: "core group", 1: "secondary group A", 2: "secondary group B", 3: "none"}
_ALONE = 3
# How strongly someone of a standing pulls a player below them, on the game's scale from 0 to 3, within a social group and outside
# it: read off the arrows of five groups on 2026-12-22, where one team leader pulled by 2 only.
_PULL = {9000: (3, 3), 7500: (2, 1), 6000: (1, 1)}
# MentoringEffect: compared with one mentoring screen, whose legend knows the same four steps.
_EFFECT = {0: "none", 1: "minor", 2: "average", 3: "significant"}
# The game has no age limit, but the younger a player, the more they take on.
_YOUNG = 23
# Who may be put into a group as an example.
_GOOD = 3
_SIZE = 3
# A second mentor adds less than the first, and training another club's player pays off less.
_SECOND, _BORROWED = 0.5, 0.5
_KEPT = 300


def groups(bridge: Bridge, max_groups: int = 4, include_borrowed: bool = True) -> dict[str, Any]:
    """The best mentoring groups by our rule of thumb, beside those there are now. The game allows a player one group only, so the
    suggested groups share nobody, and whoever sits in a present group has to leave it first."""
    players, present = _players(bridge), _present(bridge)
    able = {player["id"]: player for player in players if player["here"] and player["example"] is not None}
    learners = [player for player in able.values() if _learns(player) and (include_borrowed or not player["borrowed"])]
    allowed = [player for player in able.values() if player in learners or (player["standing_value"] > 0 and player["example"] >= _GOOD)]
    worth = {
        trio: gain for trio in combinations(sorted(player["id"] for player in allowed), _SIZE)
        if (gain := _worth([able[number] for number in trio])) > 0}
    # The best few sets of groups at each size, so that a good first group can't block a better whole.
    best: list[tuple[float, frozenset[int], tuple[Any, ...]]] = [(0.0, frozenset(), ())]
    front = best
    for _ in range(max(0, max_groups)):
        found = {
            used.union(trio): (total + gain, used.union(trio), (*chosen, trio))
            for total, used, chosen in reversed(front) for trio, gain in worth.items() if used.isdisjoint(trio)}
        front = sorted(found.values(), key=lambda item: -item[0])[:_KEPT]
        best = max(best, front, key=lambda items: items[0][0] if items else 0)
    everyone = {player["id"]: player for player in players}
    suggested = [_group([everyone[number] for number in trio]) for trio in sorted(best[0][2], key=lambda trio: -worth[trio])]
    # A suggestion the user has set up already asks nobody to move.
    kept = {frozenset(group["players"]) for group in present} & {frozenset(trio) for trio in best[0][2]}
    taken = {number for trio in best[0][2] for number in trio}
    moving = {number for trio in best[0][2] if frozenset(trio) not in kept for number in trio}
    group_now = {number: group["name"] for group in present for number in group["players"]}
    for group in suggested:
        group["exists"] = frozenset(player["id"] for player in group["players"]) in kept
        for player in group["players"]:
            player["group_now"] = group_now.get(player["id"])
    now = [
        _group([everyone[number] for number in group["players"] if number in everyone]) | {
            "name": group["name"], "must_leave": [everyone[number]["name"] for number in group["players"] if number in moving and number in everyone]}
        for group in present]
    return {
        "suggested": suggested,
        "present": now,
        "score_suggested": round(sum(group["score"] for group in suggested), 1),
        "score_present": round(sum(group["score"] for group in now), 1),
        "young_without_group": [player["name"] for player in learners if player["id"] not in taken],
        "good_example_already": [
            player["name"] for player in able.values() if player["age"] <= _YOUNG and not _learns(player)],
        "unknown_personalities": sorted({player["personality"] for player in players if player["here"] and player["example"] is None and player["personality"]}),
        "players": [_shown(player) for player in players],
    }


def _players(bridge: Bridge) -> list[dict[str, Any]]:
    rows = bridge.get("/get", [("root", "Human"), ("list", "Team.Players"), ("ref", "team:Team"), ("contexts", True), ("props", ",".join([
        "UniqueId", "Name", "Age", "Personality", "HierarchyInfluenceCategory", "SocialGroupCategory", "CanViewSocialGroup", "MentoringEffect",
        "LoanContract.IsValid"]))])["items"]
    players = []
    for raw in (row["values"] for row in rows):
        personality, standing = values.text(raw.get("Personality")), raw.get("HierarchyInfluenceCategory")
        players.append({
            "id": raw.get("UniqueId"), "name": raw.get("Name"), "age": raw.get("Age"), "personality": personality,
            "example": _EXAMPLE.get((personality or "").casefold()),
            "standing_value": standing if standing is not None else -1, "social_value": raw.get("SocialGroupCategory"),
            # Players out on loan have no place in the squad's groups.
            "here": bool(raw.get("CanViewSocialGroup")), "borrowed": bool(raw.get("LoanContract.IsValid") and raw.get("CanViewSocialGroup")),
            "effect_now": _EFFECT.get(raw.get("MentoringEffect"))})
    return players


def _present(bridge: Bridge) -> list[dict[str, Any]]:
    rows = bridge.get("/get", [("root", "Human"), ("list", "Team.MentoringGroups"), ("contexts", True), ("props", "Name,Count,IsValid")])["items"]
    return [{
        "name": row["values"].get("Name"),
        "players": [item["values"].get("UniqueId") for item in bridge.get("/get", [
            ("root", "Human"), ("list", f"Team.MentoringGroups[{index}].Players"), ("contexts", True), ("props", "UniqueId,Name")])["items"]],
    } for index, row in enumerate(rows) if row["values"].get("IsValid")]


def _learns(player: dict[str, Any]) -> bool:
    return player["age"] <= _YOUNG and player["example"] is not None and player["example"] < 5


def _gain(mentor: dict[str, Any], young: dict[str, Any]) -> float:
    """What one player passes to another: only downwards in standing, and harmful if it's a bad example.
    Appearances and age count in the game too, but how much isn't known."""
    if mentor["standing_value"] <= young["standing_value"] or None in (mentor["example"], young["example"]):
        return 0
    same = mentor["social_value"] == young["social_value"] != _ALONE
    pull = _PULL.get(mentor["standing_value"], (0, 0))[0 if same else 1]
    return (mentor["example"] - young["example"]) * pull / 3


def _worth(group: list[dict[str, Any]]) -> float:
    total = 0.0
    for young in filter(_learns, group):
        gains = sorted((_gain(other, young) for other in group if other is not young), reverse=True)
        total += sum(gain * (1 if place == 0 or gain < 0 else _SECOND) for place, gain in enumerate(gains)) * (_BORROWED if young["borrowed"] else 1)
    return total


def _group(group: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "players": [_shown(player) for player in sorted(group, key=lambda player: (-player["standing_value"], -(player["age"] or 0)))],
        "influences": [
            {"from": mentor["name"], "to": young["name"], "effect": "better" if gain > 0 else "worse",
             "same_social_group": mentor["social_value"] == young["social_value"] != _ALONE}
            for mentor, young in permutations(group, 2) if _learns(young) and (gain := _gain(mentor, young))],
        "score": round(_worth(group), 1),
    }


def _shown(player: dict[str, Any]) -> dict[str, Any]:
    return {
        **{field: player[field] for field in ("id", "name", "age", "personality", "example", "borrowed", "effect_now")},
        "standing": _STANDING.get(player["standing_value"]) if player["here"] else None,
        "social_group": _SOCIAL.get(player["social_value"]) if player["here"] else None}
