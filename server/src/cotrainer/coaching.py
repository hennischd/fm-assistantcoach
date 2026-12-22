"""Training stars per area: as the game shows them now, and an estimate with a new coach."""

from typing import Any

from .bridge import Bridge, BridgeError
from .staff import ATTRIBUTES

_ASSIGNMENTS = "Team.TeamTraining.CoachAssignments"
_CONTEXTS = [("contexts", True), ("ref", "team:Team"), ("ref", "Judge:Team.Manager"), ("ctx", "RoleMask:u:0")]
_WORKLOADS = {1: "low", 2: "normal"}

# Area -> the game's name and the two attributes its stars hang on most, besides determination, authority and motivating.
AREAS = {
    "attacking_tactical": ("AttackingTactical", "attacking", "tactical"),
    "attacking_technical": ("AttackingTechnical", "attacking", "technical"),
    "defending_tactical": ("DefendingTactical", "defending", "tactical"),
    "defending_technical": ("DefendingTechnical", "defending", "technical"),
    "possession_tactical": ("PossessionTactical", "possession", "tactical"),
    "possession_technical": ("PossessionTechnical", "possession", "technical"),
    "goalkeeping": ("Goalkeeping", "goalkeeping", "goalkeeping"),
    "fitness": ("Fitness", "fitness", "fitness"),
    "set_pieces": ("SetPieces", "set_pieces", "tactical_knowledge"),
}


def training_stars(bridge: Bridge) -> dict[str, Any]:
    """Each area with its stars, which are those of its best coach, its workload and its coaches."""
    paths = [f"{name}Category.{part}" for name, _, _ in AREAS.values() for part in ("IsAssigned", "StarRange")]
    rows = bridge.get("/get", [
        ("root", "Human"), ("list", f"{_ASSIGNMENTS}.Assignments"), *_CONTEXTS,
        ("props", ",".join(["Coach.UniqueId", "Coach.Name", *paths]))])["items"]
    workloads = bridge.get("/get", [
        ("root", "Human"), ("base", _ASSIGNMENTS), *_CONTEXTS,
        ("props", ",".join(f"CoachWorkload.{name}Category" for name, _, _ in AREAS.values()))])["values"]
    areas = []
    for area, (name, _, _) in AREAS.items():
        # Unassigned areas answer 0 stars, which means none given rather than a bad coach.
        coaches = [
            {"id": raw.get("Coach.UniqueId"), "name": raw.get("Coach.Name"), "stars": _stars(raw.get(f"{name}Category.StarRange"))}
            for raw in (item["values"] for item in rows) if raw.get(f"{name}Category.IsAssigned")]
        areas.append(_area(area, coaches, _WORKLOADS.get(workloads.get(f"CoachWorkload.{name}Category"))))
    return {"estimate": False, "areas": areas}


def with_new_coach(
    bridge: Bridge, attributes: dict[str, int], areas: list[str] | None = None, leaving: int | None = None
) -> dict[str, Any]:
    """The same areas if a coach with these attributes joined for the given areas, or for the one where they gain most.
    The present coaches keep the stars the game shows."""
    alone = {area: _estimate(attributes, area) for area in AREAS}
    now = training_stars(bridge)["areas"]
    if leaving is not None and not any(coach["id"] == leaving for area in now for coach in area["coaches"]):
        raise BridgeError(f"Nobody with the id {leaving} coaches an area.")
    before = {area["category"]: area for area in now}
    staying = {name: [coach for coach in area["coaches"] if coach["id"] != leaving] for name, area in before.items()}
    if not areas:
        areas = [max(AREAS, key=lambda area: (alone[area] - (_best(staying[area]) or 0), alone[area]))]
    unknown = set(areas) - set(AREAS)
    if unknown:
        raise BridgeError(f"Unknown area {', '.join(sorted(unknown))}. There are: {', '.join(AREAS)}.")
    areas = list(dict.fromkeys(areas))

    # Seen in the game: a second area costs a coach a full star in each. That a third costs another one is assumed.
    given = {area: max(alone[area] - (len(areas) - 1), 0) for area in areas}
    after = []
    for area in AREAS:
        coaches = staying[area] + ([{"id": None, "name": None, "stars": given[area]}] if area in given else [])
        unchanged = len(coaches) == len(before[area]["coaches"])
        # At present areas with one coach have a normal workload, with more a low one.
        workload = before[area]["workload"] if unchanged else ("low" if len(coaches) > 1 else "normal" if coaches else None)
        after.append(_area(area, coaches, workload) | {"stars_before": before[area]["stars"]})
    return {"estimate": True, "areas": after, "new_coach": {"areas": areas, "stars_if_only_area": alone}}


def _area(name: str, coaches: list[dict[str, Any]], workload: str | None) -> dict[str, Any]:
    return {"category": name, "stars": _best(coaches), "workload": workload, "coaches": coaches}


def _best(coaches: list[dict[str, Any]]) -> float | None:
    return max((coach["stars"] for coach in coaches if coach["stars"] is not None), default=None)


def _stars(value: dict[str, Any] | None) -> float | None:
    """The game counts 11 to 20 for half a star to five."""
    high = (value or {}).get("MaxValue")
    return (high - 10) / 2 if high and high > 10 else None


def _estimate(attributes: dict[str, int], area: str) -> float:
    """Our own approximation, not the game's: fitted to 14 coaches with one area each in FM 27.2.1. It met 13 exactly and
    was half a star too high for one."""
    _, main, second = AREAS[area]
    needed = [main, second, "determination", "authority", "motivating"]
    missing = [name for name in dict.fromkeys(needed) if not isinstance(attributes.get(name), int)]
    if missing:
        raise BridgeError(f"These attributes are needed as numbers from 1 to 20: {', '.join(missing)}.")
    unknown = set(attributes) - set(ATTRIBUTES)
    if unknown:
        raise BridgeError(f"Unknown attributes: {', '.join(sorted(unknown))}.")
    main, second, *character = (attributes[name] for name in needed)
    halves = 0.38 * (0.5 * main + 0.1 * second + 0.4 * sum(character) / 3) + 2.3
    return min(max(int(halves + 0.5), 1), 10) / 2
