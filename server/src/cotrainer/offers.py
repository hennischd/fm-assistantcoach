"""Open transfer and loan offers, for the club's own players and those the user has made."""

from typing import Any

from .bridge import Bridge, BridgeError
from .values import text

_ACTIVITY = "Club.TransferActivity"
# Checked with two loan offers for a player of the second team: both lists had him, so the direction comes from the seller instead.
_LISTS = ["TransferActivityPlayerListOut", "TransferActivityPlayerListIn"]
_TABLE = "TransferActivityTable"
# The game's own hints to an offer name every term, the columns of its table only the first ones.
_TERMS = {
    "fee_terms": ["TransferFeesTooltipList"],
    "clauses": ["TransferClausesTooltipList", "LoanClausesTooltipList"],
    "options": ["LoanOptionsTooltipList"],
    "purchase_after_loan": ["LoanToBuyFeesTooltipList", "LoanFutureFeesTooltipList", "LoanFutureClausesTooltipList"],
}


def offers(bridge: Bridge) -> dict[str, Any]:
    """Every open offer. counted is the game's own number, which may be higher if it left one out of its lists."""
    human = [("root", "Human"), ("contexts", True)]
    try:
        counted = bridge.get("/get", [*human, ("base", _ACTIVITY), ("props", "TransferOffersPlayerCountAll,TransferOffersRequireResponseCountAll")])["values"]
    except BridgeError as error:
        if "Not on the list of checked reads" in str(error):
            raise BridgeError("The plugin in the game is too old to read offers. Install the current one.") from error
        raise
    own = bridge.get("/get", [*human, ("props", "Club.Name")])["values"].get("Club.Name")
    paths = ["BuyingClub.Name", "SellingClub.Name", "TransferOfferTypeString", "TransferOfferStatusString", "OfferRequiresResponse",
             f"{_TABLE}FeeString1", f"{_TABLE}FeeString2", f"{_TABLE}DurationString", *(path for lists in _TERMS.values() for path in lists)]
    found: list[dict[str, Any]] = []
    seen = set()
    for name in _LISTS:
        people = bridge.get("/get", [*human, ("list", f"{_ACTIVITY}.{name}"), ("props", "Person.UniqueId,Person.Name")])["items"]
        for index, person in enumerate(row["values"] for row in people):
            if person.get("Person.UniqueId") in seen:
                continue
            seen.add(person.get("Person.UniqueId"))
            rows = bridge.get("/get", [*human, ("list", f"{_ACTIVITY}.{name}[{index}].TransferOffers"), ("props", ",".join(paths))])["items"]
            found += [_offer(person, row["values"], own) for row in rows]
    return {"counted": counted.get("TransferOffersPlayerCountAll"), "to_answer": counted.get("TransferOffersRequireResponseCountAll"), "offers": found}


def _offer(person: dict[str, Any], raw: dict[str, Any], own: str | None) -> dict[str, Any]:
    selling = own is not None and raw.get("SellingClub.Name") == own
    offer = {
        "player_id": person.get("Person.UniqueId"), "player": person.get("Person.Name"),
        "direction": "for_own_player" if selling else "by_user",
        "club": raw.get("BuyingClub.Name" if selling else "SellingClub.Name"),
        "kind": text(raw.get("TransferOfferTypeString")), "status": text(raw.get("TransferOfferStatusString")),
        "answer_needed": raw.get("OfferRequiresResponse"),
        "money": [shown for column in ("FeeString1", "FeeString2") if (shown := text(raw.get(_TABLE + column)))],
        "duration": text(raw.get(f"{_TABLE}DurationString")),
    }
    return offer | {field: terms for field, lists in _TERMS.items() if (terms := [_term(one) for path in lists for one in raw.get(path) or []])}


def _term(raw: dict[str, Any]) -> dict[str, Any]:
    """An option such as "can be recalled" has a name only."""
    value = text(raw.get("DisplayValue"))
    return {"name": text(raw.get("PropertyValue"))} | ({"value": value} if value else {})
