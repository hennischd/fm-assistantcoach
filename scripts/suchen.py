"""Sucht mit dem neuen Plugin einmal selbst nach Innenverteidigern, liest die Treffer und stellt den alten Filter wieder her.

Aufruf im Ordner server/ des eingebauten Stands: uv run python suchen.py <Zielordner>
Vorher Spielstände sichern, nicht während eines Spiels. Verändert nur den Filter der Spielersuche."""
import json
import sys
import time
import urllib.request
from pathlib import Path

from cotrainer import condition, scouting, tactics
from cotrainer.bridge import Bridge, BridgeError

CENTRE_BACK = 16
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
bridge = Bridge()
human = [("root", "Human"), ("contexts", True)]
LIST = [*human, ("list", "HumanPersonSearch.PersonList"), ("ctx", "Type:1")]


def state():
    return bridge._ask("/get", [("root", "Human"), ("props", "Club.Name,Team.Name")])["values"], tactics.managed_tactic(bridge)


def check(name):
    if state() != start:
        sys.exit(f"ABBRUCH: Verein, Team oder Aufstellung weichen ab nach {name}. Im Spiel nichts speichern.")


def keep(name, answer, began):
    print(name, f"{time.time() - began:.1f} s", {key: answer.get(key) for key in ("count", "total", "error", "position", "quickFilters", "restored") if key in answer}, flush=True)
    (out / f"roh-{name}.json").write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    check(name)
    return answer


def ask(name, query):
    began = time.time()
    try:
        answer = bridge._ask("/get", query)
    except BridgeError as error:
        answer = {"error": str(error)}
    return keep(name, answer, began)


def post(name, path):
    began = time.time()
    request = urllib.request.Request(bridge.url + path, data=b"", headers={"X-CoTrainer": "true"}, method="POST")
    with bridge._opener.open(request, timeout=80) as response:
        return keep(name, json.load(response), began)


def settled(name):
    before = None
    for number in range(10):
        total = ask(f"{name}-anzahl{number}", [*LIST, ("take", 1), ("props", "UniqueId,Name")]).get("total")
        if total is not None and total == before:
            return total
        before = total
        time.sleep(3)
    return before


start = state()
print("vorher", settled("vorher"))
fields = ",".join([*scouting._IDENTITY, *scouting._OPINION, "ScoutingKnowledgeLevel", "IsPlayer", *condition.ATTRIBUTE_PATHS])
try:
    for name, known in (("bekannt", "true"), ("alle", "false")):
        post(f"suche-{name}", f"/player-search?position={CENTRE_BACK}&known={known}")
        total = settled(name)
        if total:
            ask(f"{name}-seite1", [*LIST, *condition.ATTRIBUTE_CONTEXTS, ("skip", 0), ("take", 200), ("props", fields)])
            ask(f"{name}-sterne", [*LIST, ("ctx", f"PositionMask:u:{CENTRE_BACK}"), ("ctx", "InPossession:true"), ("skip", 0), ("take", 50), ("props", "UniqueId,PositionalAbilitiesRoleTable")])
        # Zurücksetzen nach jeder Suche, damit die nächste wieder den Filter des Nutzers sichert.
        post(f"zurueck-{name}", "/player-search/restore")
finally:
    print("nachher", settled("nachher"), "(soll so viele wie vorher sein)")
ask("personal-nachher", [*human, ("list", "HumanPersonSearch.PersonList"), ("ctx", "Type:2"), ("take", 5), ("props", "UniqueId,Name,IsPlayer,JobString")])
print("Fertig, Verein, Team und Aufstellung wie am Anfang")
