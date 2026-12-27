"""Offers against the answers the game gave on 2026-12-27 for two loan offers."""

import pytest

from cotrainer import offers
from cotrainer.bridge import BridgeError

PLAIN = {
    "BuyingClub.Name": "P. Ferreira", "SellingClub.Name": "1. FC Köln", "TransferOfferTypeString": "Leihvertrag",
    "TransferOfferStatusString": "Angebot abgegeben", "OfferRequiresResponse": True,
    "TransferActivityTableFeeString1": "<b>25K € (25K €)/Monat</b>", "TransferActivityTableFeeString2": "Gehälter: <b>60 % (60%)</b>",
    "TransferActivityTableDurationString": "Ende der Saison", "TransferFeesTooltipList": [], "TransferClausesTooltipList": [],
    "LoanClausesTooltipList": [{"PropertyValue": "Vereinbarte Einsatzzeiten", "DisplayValue": "Rotationsspieler"}],
    "LoanOptionsTooltipList": [{"PropertyValue": "Kann zurückbeordert werden", "DisplayValue": ""}],
    "LoanToBuyFeesTooltipList": [], "LoanFutureFeesTooltipList": [], "LoanFutureClausesTooltipList": []}
TO_BUY = PLAIN | {
    "BuyingClub.Name": "Alverca SAD", "TransferOfferTypeString": "Leihe mit Kaufoption",
    "LoanToBuyFeesTooltipList": [{"PropertyValue": "Kaufoption", "DisplayValue": "725.000 €"}],
    "LoanFutureFeesTooltipList": [{"PropertyValue": "Kaufverpflichtung nach absolvierten Spielen", "DisplayValue": "130.000 € nach 50 Ligaeinsätzen"}]}
NEVES, WANTED = {"Person.UniqueId": 1, "Person.Name": "Gil Neves"}, {"Person.UniqueId": 2, "Person.Name": "Wunschspieler"}


def answer(answers, lists):
    def get(q):
        if "list" in q:
            return 200, {"items": [{"values": one} for one in lists.get(q["list"][0], [])]}
        return 200, {"values": {"Club.Name": "1. FC Köln", "Team.Name": "1. FC Köln", "TransferOffersPlayerCountAll": 3, "TransferOffersRequireResponseCountAll": 2}}

    answers["/get"] = get


def test_every_offer_once_with_all_terms(fake):
    bridge, answers, _ = fake
    place = "Club.TransferActivity.TransferActivityPlayerList"
    answer(answers, {
        f"{place}Out": [NEVES], f"{place}In": [NEVES, WANTED], f"{place}Out[0].TransferOffers": [PLAIN, TO_BUY], f"{place}In[0].TransferOffers": [PLAIN, TO_BUY],
        f"{place}In[1].TransferOffers": [PLAIN | {"BuyingClub.Name": "1. FC Köln", "SellingClub.Name": "Hull"}]})
    result = offers.offers(bridge)
    assert (result["counted"], result["to_answer"]) == (3, 2)
    assert [(one["player"], one["club"], one["direction"]) for one in result["offers"]] == [
        ("Gil Neves", "P. Ferreira", "for_own_player"), ("Gil Neves", "Alverca SAD", "for_own_player"), ("Wunschspieler", "Hull", "by_user")]
    first, second = result["offers"][:2]
    assert first["money"] == ["25K € (25K €)/Monat", "Gehälter: 60 % (60%)"]
    assert first["clauses"] == [{"name": "Vereinbarte Einsatzzeiten", "value": "Rotationsspieler"}]
    assert first["options"] == [{"name": "Kann zurückbeordert werden"}]
    assert "purchase_after_loan" not in first
    assert [one["value"] for one in second["purchase_after_loan"]] == ["725.000 €", "130.000 € nach 50 Ligaeinsätzen"]


def test_no_offers(fake):
    bridge, answers, _ = fake
    answer(answers, {})
    assert offers.offers(bridge)["offers"] == []


def test_older_plugin(fake):
    bridge, answers, _ = fake
    answers["/get"] = lambda q: (400, "Not on the list of checked reads: Human/Club.TransferActivity.") if "base" in q else (200, {"values": {}})
    with pytest.raises(BridgeError, match="too old to read offers"):
        offers.offers(bridge)
