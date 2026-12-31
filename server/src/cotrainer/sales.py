"""Who could be sold for money without the best eleven getting weaker: what they'd bring, who takes over, what speaks against it.

Everything comes from what the game shows the manager: value, wage, contract, age, loans, stars and the attributes behind the
index of ratings.py. What counts as weaker, and who is kept for later, are our own rules of thumb, not the game's. The result
holds codes and numbers; the page words them. Nothing is changed in the game."""

import re
from datetime import date
from typing import Any

from . import club, matchup, outlook, planning, player, ratings, tactics, talents, values
from .bridge import Bridge

# What to do with those who may go, and why others should stay.
LEVELS = ["sell", "later", "replace"]
KEEP = ["eleven", "loans", "injuries", "talent", "successor"]
# So many points of the index less over the whole eleven are no more than chance. The best eleven draws the same line.
_WEAKER = matchup.NOISE
# Whoever is out for less than this is back before a sale would be felt.
_LONG_OUT = 28
# A contract this young was signed for a reason, be it a new player's or a renewed one.
_FRESH = 183
# The game has the transfer status only as a text in its own language.
_LISTED = re.compile(r"gelistet|(auf der )?transferliste|(transfer[- ]?)?listed", re.IGNORECASE)


def sales(bridge: Bridge) -> dict[str, Any]:
    """candidates, those to sell first and the most money on top; keep, who should stay and why; together, whom of them all at once."""
    places, everyone = planning.read(bridge)
    squad = planning.own(everyone)
    signed = {one["id"]: one for one in player.contracts(bridge)["players"]}
    plan = outlook.outlook(bridge, (places, everyone), signed)
    strength = _Strength(places, squad, ratings.recent(bridge)["players"], tactics.managed_tactic(bridge)["lineup"])
    budget, currency, _ = club.transfer_budget(bridge)
    day = outlook.day(plan["game_date"])

    own = [one for one in plan["players"] if not one["borrowed"] and one["id"] in squad]
    known = [one for one in own if one["id"] in signed]
    candidates, keep = [], []
    for one in known:
        found = _about(one, signed[one["id"]])
        after = strength.without({one["id"]})
        if stays := _stays(one, after["weaker"], plan["positions"]):
            keep.append(found | {"keep": stays})
            continue
        moves = strength.moves(one["id"], {entry["position"] for entry in after["short"]})
        takes_over = strength.newcomers({one["id"]})
        takes_over += [move for move in moves if move["id"] not in {other["id"] for other in takes_over}]
        speaks_against = _against(one, signed[one["id"]], after["short"], moves, takes_over, day)
        level = "replace" if after["short"] else "later" if speaks_against else "sell"
        # A place in the eleven or a gap in the cover says more than being counted or not.
        only_eleven = bool(after["short"] or _unsteady(takes_over)) or any(other["in"] == "eleven" for other in takes_over)
        candidates.append(found | {
            "level": level, "for": _for(one, signed[one["id"]], only_eleven), "against": speaks_against, "takes_over": takes_over})
    candidates.sort(key=lambda one: (LEVELS.index(one["level"]), *_money_first(one)))
    keep.sort(key=_money_first)

    together: list[dict[str, Any]] = []
    for one in candidates:
        if one["level"] != "sell" or not one["value_from"]:
            continue
        gone = {one["id"], *(other["id"] for other in together)}
        after = strength.without(gone)
        if not after["weaker"] and not after["short"] and not _unsteady(strength.newcomers(gone)):
            together.append(one)
    return {
        "game_date": plan["game_date"], "currency": currency, "transfer_budget": budget, "candidates": candidates, "keep": keep,
        "together": {
            "players": [{"id": one["id"], "name": one["name"]} for one in together],
            **{field: sum(one[field] for one in together) for field in ("value_from", "value_to")}},
        "borrowed": [one["name"] for one in plan["players"] if one["borrowed"]],
        # The game keeps their contracts with another team, and with them what they are worth.
        "without_value": [one["name"] for one in own if one["id"] not in signed],
        "unreadable": plan["unreadable"],
        "guide": {"weaker": _WEAKER, "long_out": _LONG_OUT, "fresh": _FRESH, "talent_age": talents.YOUNG, "talent_room": talents.ROOM}}


class _Strength:
    """What the squad is worth without some of its players: the best eleven by index, and the cover by stars."""

    def __init__(self, places: planning.Places, squad: planning.Players, rated: list[dict[str, Any]], lineup: list[dict[str, Any]]):
        self.places, self.squad = places, squad
        seats = [matchup.Place(slot, {}) for slot in lineup]
        self.worth = {one["id"]: [seat.index(one) for seat in seats] for one in rated if one["id"] in squad}
        self.positions = [seat.position for seat in seats]

        def those(fits: Any) -> list[Any]:
            return [number for number in self.worth if fits(squad[number])]

        # Injured players come back and borrowed ones leave. So the eleven has to hold today, without the borrowed, and
        # until the long-term injured are fit.
        self.squads = {
            "eleven": those(lambda one: not one["loaned_out"]),
            "loans": those(lambda one: not one["borrowed"]),
            "injuries": those(lambda one: not one["loaned_out"] and not _long_out(one))}
        self.best = {name: self._eleven(numbers) for name, numbers in self.squads.items()}
        self.cover = planning.depth(places, squad)
        self.groups = planning.grouped(places)
        # What it takes to stand in where the cover is thin: about as good as the last who does so today.
        self.stand_ins = {entry["position"]: self._stand_ins(entry, self.cover, set(), 0) for entry in self.cover}
        self.bars = {position: found[-1][0] - planning.GOOD_ENOUGH for position, found in self.stand_ins.items() if found}

    def without(self, gone: set[Any]) -> dict[str, list[dict[str, Any]]]:
        """weaker: which of the elevens lose more than chance, with the points; None if a place stays empty. short: positions
        with less cover than today; stand_in if only somebody goes who isn't good enough to count, but is the next best."""
        weaker = []
        for name, numbers in self.squads.items():
            before = self.best[name]
            if gone.isdisjoint(before):
                continue
            after = self._eleven([number for number in numbers if number not in gone])
            points = None if after.count(None) > before.count(None) else round(self._sum(before) - self._sum(after), 1)
            if points is None or points > _WEAKER:
                weaker.append({"reason": name, "points": points})
        cover, short = self._cover_without(gone), []
        for now, then in zip(self.cover, cover, strict=True):
            position, missing = now["position"], len(now["players"]) - len(then["players"])
            stand_ins = self.stand_ins[position]
            if missing > 0 or stand_ins and len(self._stand_ins(then, cover, gone, self.bars[position])) < len(stand_ins):
                short.append({"position": position, "have": len(then["players"]), "wanted": now["wanted"], "stand_in": missing <= 0})
        return {"weaker": weaker, "short": short}

    def newcomers(self, gone: set[Any]) -> list[dict[str, Any]]:
        """Who moves into the best eleven for them, and who then counts as cover without having done so before."""
        before, found = self.best["eleven"], []
        if not gone.isdisjoint(before):
            after = self._eleven([one for one in self.squads["eleven"] if one not in gone])
            found = [(one, position, "eleven") for one, position in zip(after, self.positions, strict=True) if one is not None and one not in before]
        told = {option["id"] for entry in self.cover for option in entry["players"]} | {one for one, _, _ in found}
        found += [(option["id"], entry["position"], "cover") for entry in self._cover_without(gone) for option in entry["players"] if option["id"] not in told]
        return [{**self._person(one), "position": position, "in": where} for one, position, where in found]

    def moves(self, number: Any, short: set[Any]) -> list[dict[str, Any]]:
        """Why a sale leaves a gap at another position: who has to move over, one after the other, from there to the player's own."""
        def counted(cover: list[dict[str, Any]]) -> dict[Any, Any]:
            return {option["id"]: entry["position"] for entry in cover for option in entry["players"]}

        before, after = counted(self.cover), counted(self._cover_without({number}))
        ways: list[tuple[Any, list[Any]]] = [(before.get(number), [])]
        seen = {before.get(number)}
        for position, movers in ways:
            if position in short:
                return [{**self._person(one), "from": before[one], "position": after[one], "in": "moves"} for one in movers]
            for one, there in after.items():
                if there == position and (origin := before.get(one)) is not None and origin not in seen:
                    seen.add(origin)
                    ways.append((origin, [*movers, one]))
        return []

    def _person(self, number: Any) -> dict[str, Any]:
        one = self.squad[number]
        return {**{field: one[field] for field in ("id", "name", "injured", "expected_absence", "borrowed")}, "long_out": _long_out(one)}

    def _stand_ins(self, entry: dict[str, Any], cover: list[dict[str, Any]], gone: set[Any], bar: float) -> list[tuple[float, Any]]:
        """The next best for what an entry of the cover lacks, out of those counted nowhere."""
        counted = {option["id"] for one in cover for option in one["players"]}
        found = [(max(stars), number) for number, one in self.squad.items() if number not in counted | gone and not one["loaned_out"]
                 and (stars := [value for place in self.groups[entry["position"] or ""] if (value := place["stars"].get(number))])]
        found.sort(key=lambda one: -one[0])
        return [one for one in found if one[0] >= bar][:entry["wanted"] - len(entry["players"])]

    def _cover_without(self, gone: set[Any]) -> list[dict[str, Any]]:
        return planning.depth(self.places, {number: one for number, one in self.squad.items() if number not in gone})

    def _eleven(self, numbers: list[Any]) -> list[Any]:
        chosen = matchup.assign([self.worth[number] for number in numbers], len(self.positions))
        return [None if at is None else numbers[at] for at in chosen]

    def _sum(self, eleven: list[Any]) -> float:
        return sum(self.worth[number][place] for place, number in enumerate(eleven) if number is not None)


def _about(one: dict[str, Any], contract: dict[str, Any]) -> dict[str, Any]:
    amounts = values.amounts(contract["value"])
    return {
        **{field: one[field] for field in ("id", "name", "age", "injured", "expected_absence", "loaned_out", "loan_until", "contract_until", "counts_at")},
        "value": contract["value"], "value_from": min(amounts, default=None), "value_to": max(amounts, default=None),
        **{field: contract[field] for field in ("wage", "agreed_playing_time", "transfer_status")}}


def _stays(one: dict[str, Any], weaker: list[dict[str, Any]], positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reasons = list(weaker)
    # Without their potential nobody can tell what a young player may become, so they are kept as well.
    if one["age"] and one["age"] <= talents.YOUNG and (one["growth"] is None or one["growth"] >= talents.ROOM):
        reasons.append({"reason": "talent", "stars": one["ability_stars"], "potential": one["potential_stars"]})
    if needed := outlook.steps_up(one, positions):
        reasons.append({"reason": "successor", "positions": [gap["position"] for gap in needed]})
    return reasons


def _for(one: dict[str, Any], contract: dict[str, Any], only_eleven: bool) -> list[dict[str, Any]]:
    """Why now, and last why the player can be spared at all. The contract and the age are the outlook's."""
    reasons: list[dict[str, Any]] = [{"reason": "listed"}] if _LISTED.fullmatch(contract["transfer_status"] or "") else []
    if contract["offers"]:
        reasons.append({"reason": "offers", "count": contract["offers"]})
    if contract["interested_clubs"]:
        reasons.append({"reason": "interest", "count": contract["interested_clubs"]})
    spare = "eleven" if only_eleven or one["loaned_out"] else "covered" if one["counts_at"] else "not_counted"
    return [*reasons, *one["leaving"], {"reason": spare, "position": one["counts_at"]}]


def _against(one: dict[str, Any], contract: dict[str, Any], short: list[dict[str, Any]], moves: list[dict[str, Any]],
             takes_over: list[dict[str, Any]], today: date | None) -> list[dict[str, Any]]:
    reasons = [{"reason": "cover", **entry, "moved": [move["name"] for move in moves if move["from"] == entry["position"]]} for entry in short] + _unsteady(takes_over)
    if one["injured"]:
        reasons.append({"reason": "injured"})
    if one["loaned_out"]:
        reasons.append({"reason": "loaned_out", "buy_option": outlook.buy_option(contract["loan"])})
    since = outlook.day(contract["contract_from"])
    if since and today and 0 <= (today - since).days < _FRESH:
        reasons.append({"reason": "fresh", "date": contract["contract_from"]})
    return reasons


def _unsteady(takes_over: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """New cover nobody can build on yet. For the eleven the other two elevens have seen to that."""
    return [{"reason": reason, "name": one["name"]} for one in takes_over if one["in"] == "cover"
            for reason, field in (("cover_injured", "long_out"), ("cover_borrowed", "borrowed")) if one[field]]


def _long_out(one: dict[str, Any]) -> bool:
    days = one["shortest_absence_days"]
    return one["injured"] and (days is None or days >= _LONG_OUT)


def _money_first(one: dict[str, Any]) -> tuple[bool, float]:
    """By the lower end of the value, which is what one can count on."""
    return one["value_from"] is None, -(one["value_from"] or 0)
