"""Training stars per area: as the game shows them now, and an estimate with a new coach."""

from typing import Any

from .bridge import Bridge, BridgeError
from .staff import ATTRIBUTES, MANAGER, division_staff, people, search_staff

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
    return _shown(*_read(bridge))


def _read(bridge: Bridge) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    paths = [f"{name}Category.{part}" for name, _, _ in AREAS.values() for part in ("IsAssigned", "CanEdit", "StarRange")]
    rows = bridge.get("/get", [
        ("root", "Human"), ("list", f"{_ASSIGNMENTS}.Assignments"), *_CONTEXTS,
        ("props", ",".join(["Coach.UniqueId", "Coach.Name", *paths]))])["items"]
    workloads = bridge.get("/get", [
        ("root", "Human"), ("base", _ASSIGNMENTS), *_CONTEXTS,
        ("props", ",".join(f"CoachWorkload.{name}Category" for name, _, _ in AREAS.values()))])["values"]
    return rows, workloads


def _shown(rows: list[dict[str, Any]], workloads: dict[str, Any]) -> dict[str, Any]:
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


def candidates(bridge: Bridge, area: str, target: float | None = None, limit: int = 10) -> dict[str, Any]:
    """Who of the game's staff search and of the other clubs in the division would give an area the most stars, by our
    estimate, clubless people included: those who reach the target, half a star more than now unless given, or the best there are if nobody does."""
    _known(area)
    now = next(entry["stars"] for entry in training_stars(bridge)["areas"] if entry["category"] == area)
    if target is None:
        target = min((now or 0) + 0.5, 5)
    everyone, sources = _available(bridge)
    chosen = suited(everyone, area, target, limit)
    return {"estimate": True, "category": area, "stars_now": now, "looked_at": sources} | chosen


def _available(bridge: Bridge) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Everyone outside the user's club we can read, and how many people each source gave."""
    found, division = search_staff(bridge)["staff"], division_staff(bridge)["staff"]
    own = {person["id"] for person in people(bridge)["staff"]}
    everyone = {person["id"]: person for person in [*found, *division] if person["id"] not in own}
    return list(everyone.values()), {"staff_search": len(found), "division": len(division)}


def market(bridge: Bridge) -> dict[str, Any]:
    """Everyone candidates() chooses from, with the stars we'd expect in each area, to choose by area without
    asking the game again. "ranks" are the same estimates before rounding, to order equal stars."""
    everyone, sources = _available(bridge)
    needed = {area: _needed(area) for area in AREAS}
    counting = sorted({name for names in needed.values() for name in names})  # thousands of people: leave the rest out
    staff = []
    for person in everyone:
        if person["job_type"] == MANAGER and not person["free"]:
            continue
        try:
            exact = {area: _halves(person["attributes"], area) for area in AREAS}
        except BridgeError:  # the game shows no attributes for directors or doctors
            continue
        staff.append({name: person.get(name) for name in ("id", "name", "age", "club", "job", "contract_ends", "free")}
                     | {key: {name: person.get(key, {}).get(name) for name in counting} for key in ("attributes", "levels")}
                     | {"stars": {area: _rounded(value) for area, value in exact.items()}, "ranks": exact})
    return {"looked_at": sources, "needed": needed, "staff": staff}


def suited(staff: list[dict[str, Any]], area: str, target: float | None = None, limit: int = 10) -> dict[str, Any]:
    """The choice candidates() makes, from people already read. Managers with a club
    are left out: they'd hardly come for one area."""
    _known(area)
    needed = _needed(area)
    found = []
    for someone in staff:
        if someone["job_type"] == MANAGER and not someone["free"]:
            continue
        try:
            exact = _halves(someone["attributes"], area)
        except BridgeError:  # the game shows no attributes for directors or doctors
            continue
        found.append((exact, {name: someone[name] for name in ("id", "name", "age", "club", "job", "contract_ends", "free")}
                      | {"can_be_offered_contract": someone.get("can_be_offered_contract"), "stars": _rounded(exact)}
                      | {key: {name: someone[key][name] for name in needed} for key in ("attributes", "levels")}))
    found.sort(key=lambda one: -one[0])
    best = [person for _, person in found]
    reaching = [person for person in best if target is not None and person["stars"] >= target]
    return {
        "needed": needed, "target": target, "reaching": len(reaching) if target is not None else None,
        "candidates": (reaching or best)[:limit]}


def _needed(area: str) -> list[str]:
    """The attributes an area's stars hang on in our estimate, the one that counts most first."""
    _, main, second = AREAS[area]
    return list(dict.fromkeys([main, "determination", "authority", "motivating", second]))


def _known(area: str) -> None:
    if area not in AREAS:
        raise BridgeError(f"Unknown area {area}. There are: {', '.join(AREAS)}.")


def best_assignment(bridge: Bridge) -> dict[str, Any]:
    """Who should coach what for the most stars over all areas, and which coaches change for it.

    Every area gets one leading coach. Those left over join an area with a single coach to lighten its workload."""
    rows, workloads = _read(bridge)
    now = {area["category"]: area for area in _shown(rows, workloads)["areas"]}
    attributes = {person["id"]: person["attributes"] for person in people(bridge)["staff"]}
    coaches = []
    for raw in (item["values"] for item in rows):
        number = raw.get("Coach.UniqueId")
        current = [area for area, entry in now.items() if any(coach["id"] == number for coach in entry["coaches"])]
        # Specialists, such as goalkeeping coaches, can only be given their own area.
        possible = [area for area, (name, _, _) in AREAS.items() if raw.get(f"{name}Category.CanEdit") or area in current]
        stars = {}
        for area in possible:
            shown = next((coach["stars"] for coach in now[area]["coaches"] if coach["id"] == number), None)
            try:
                guess = _estimate(attributes.get(number, {}), area)
            except BridgeError:
                guess = None
            # What the game shows counts. For a coach with several areas only our guess says what one alone would give,
            # so it takes the more careful of the two ways to work it out.
            if shown and len(current) == 1:
                guess = shown
            elif shown:
                guess = min(shown + len(current) - 1, guess or 5)
            if guess is not None:
                stars[area] = guess
        coaches.append({"id": number, "name": raw.get("Coach.Name"), "now": current, "stars": stars})

    led = _leaders(coaches)
    for coach in sorted(coaches, key=lambda coach: -max(coach["stars"].values(), default=0)):
        if led[coach["id"]] or not coach["stars"]:
            continue
        helpers = {area: sum(area in areas for areas in led.values()) for area in AREAS}
        led[coach["id"]] = [min(coach["stars"], key=lambda area: (helpers[area], area not in coach["now"], -coach["stars"][area]))]

    areas = []
    for area in AREAS:
        given = [
            {"id": coach["id"], "name": coach["name"], "stars": max(coach["stars"][area] - (len(led[coach["id"]]) - 1), 0)}
            for coach in coaches if area in led[coach["id"]]]
        workload = "low" if len(given) > 1 else "normal" if given else None
        areas.append(_area(area, given, workload) | {"stars_before": now[area]["stars"], "workload_before": now[area]["workload"]})
    changes = [
        {"id": coach["id"], "name": coach["name"], "from": coach["now"], "to": led[coach["id"]]}
        for coach in coaches if set(coach["now"]) != set(led[coach["id"]])]
    return {"estimate": True, "areas": areas, "changes": changes}


def _leaders(coaches: list[dict[str, Any]]) -> dict[Any, list[str]]:
    """The areas each coach leads so that the stars over all areas are the most possible. Goes through the coaches one by
    one, keeping the best result for every set of areas led so far. Among equals, fewer areas per coach and fewer changes win."""
    names = list(AREAS)
    best: dict[int, tuple[float, dict[Any, int]]] = {0: (0.0, {})}
    for coach in coaches:
        able = sum(1 << names.index(area) for area in coach["stars"])
        options = []
        chosen = able
        while chosen:
            areas = [area for i, area in enumerate(names) if chosen >> i & 1]
            stars = sum(max(coach["stars"][area] - (len(areas) - 1), 0) for area in areas)
            options.append((chosen, stars - 0.01 * (len(areas) - 1) + 0.001 * sum(area in coach["now"] for area in areas)))
            chosen = (chosen - 1) & able
        extended = dict(best)
        for done, (total, plan) in best.items():
            for chosen, gain in options:
                if not done & chosen and total + gain > extended.get(done | chosen, (-1.0,))[0]:
                    extended[done | chosen] = (total + gain, plan | {coach["id"]: chosen})
        best = extended
    plan = max(best.values(), key=lambda one: one[0])[1]
    return {coach["id"]: [area for i, area in enumerate(names) if plan.get(coach["id"], 0) >> i & 1] for coach in coaches}


def _area(name: str, coaches: list[dict[str, Any]], workload: str | None) -> dict[str, Any]:
    return {"category": name, "stars": _best(coaches), "workload": workload, "coaches": coaches}


def _best(coaches: list[dict[str, Any]]) -> float | None:
    return max((coach["stars"] for coach in coaches if coach["stars"] is not None), default=None)


def _stars(value: dict[str, Any] | None) -> float | None:
    """The game counts 11 to 20 for half a star to five."""
    high = (value or {}).get("MaxValue")
    return (high - 10) / 2 if high and high > 10 else None


def _estimate(attributes: dict[str, int], area: str) -> float:
    return _rounded(_halves(attributes, area))


def _rounded(halves: float) -> float:
    return min(max(int(halves + 0.5), 1), 10) / 2


def _halves(attributes: dict[str, int], area: str) -> float:
    """Half stars before rounding. Our own approximation, not the game's: fitted to 14 coaches with one area each in
    FM 27.2.1. It met 13 exactly and was half a star too high for one."""
    _, main, second = AREAS[area]
    needed = [main, second, "determination", "authority", "motivating"]
    missing = [name for name in dict.fromkeys(needed) if not isinstance(attributes.get(name), int)]
    if missing:
        raise BridgeError(f"These attributes are needed as numbers from 1 to 20: {', '.join(missing)}.")
    unknown = set(attributes) - set(ATTRIBUTES)
    if unknown:
        raise BridgeError(f"Unknown attributes: {', '.join(sorted(unknown))}.")
    main, second, *character = (attributes[name] for name in needed)
    return 0.38 * (0.5 * main + 0.1 * second + 0.4 * sum(character) / 3) + 2.3
