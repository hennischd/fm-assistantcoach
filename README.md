# FM CoTrainer

Ein eigener Co-Trainer für Football Manager 27. Er liest die laufende Karriere über die Datenschicht, aus der das Spiel seine
Bildschirme füllt, nicht aus dem Arbeitsspeicher. Dadurch gilt der Scouting-Nebel des Spiels auch hier.

Geprüft mit FM 27.2.1 auf dem Mac. Welche Version was gebracht hat, steht in den [Änderungen](CHANGELOG.md).

Trainingsplan und Spielstile sind angelehnt an [Kaderkompass](https://github.com/grimmok/Kaderkompass) von grimmok. Alle
Projekte, auf denen der Co-Trainer aufbaut, stehen unter [Vorbilder und Quellen](#vorbilder-und-quellen).

| | macOS (Apple Silicon) | Windows |
|---|---|---|
| Plugin | geprüft im Spiel mit FM 27.2.1 | geprüft im Spiel mit FM 27.2.1 |
| Server | automatische Tests | automatische Tests |

**[Was der Co-Trainer kann](#was-der-co-trainer-kann)** · **[Zur Installation für Mac und Windows](#installation)**

## So sieht es aus

![Startseite mit „Heute wichtig“, Startelf und Aufstellungsvorschlägen](docs/screenshots/start.webp)

| Taktik und Spiele | Training |
|---|---|
| ![Taktik mit und ohne Ball](docs/screenshots/taktik.webp) | ![Belastung der Spieler und Trainingswoche](docs/screenshots/training.webp) |
| **Kaderplanung** | **Mitarbeiter** |
| ![Dünn besetzte Positionen](docs/screenshots/kaderplanung.webp) | ![Mitarbeiter nach den wichtigsten Attributen eines Jobs](docs/screenshots/mitarbeiter.webp) |

Das Aussehen lässt sich umschalten, hier „FM hell“:

![Startseite im hellen Aussehen](docs/screenshots/fm-hell.webp)

Die Bilder zeigen die lokale Seite mit gespeicherten Daten aus einer FM27-Karriere. Der Name des Cheftrainers ist ersetzt.

## Was der Co-Trainer kann

Die Seite ist aufgebaut wie die Menüs im Spiel. Jeder Punkt unten ist ein eigener Menüpunkt, und alles hier geht ohne KI.

Vorschläge und Einschätzungen sind Faustregeln des Co-Trainers, keine Wertung des Spiels. Umsetzen musst du sie selbst: Er ändert
nichts an deiner Karriere. Nur die weltweite Spielersuche [verstellt einen Filter](#gut-zu-wissen).

### Portal

- **Übersicht:** „Heute wichtig“ nennt bis zu fünf Themen, das dringendste zuerst, zum Beispiel Ausfälle in der Startelf, Angebote,
  müde Spieler, schlechte Moral oder auslaufende Verträge. Darunter stehen deine Startelf und wen du besser aufstellen könntest.
- **Termine:** die nächsten Spiele, die Regeln dafür und wer mit einer Berufung ins Nationalteam rechnet.
- **Posteingang:** ungelesene Nachrichten und der Text der Nachrichten, die du im Spiel schon geöffnet hast.

### Mannschaft

- **Übersicht:** dein Kader mit Kondition, Spielpraxis, Moral und Note. Ein Klick auf einen Namen öffnet die Seite des Spielers mit
  Attributen und ihrem Verlauf, passendem Trainingsschwerpunkt, Vertrag, Form und Karriere.
- **Rollen:** ein Index von 0 bis 100, wie gut jeder Spieler zu jeder Rolle passt, auf Wunsch mit zweiter Mannschaft und U19. Zwei Spieler
  kannst du direkt vergleichen.
- **Talente:** wer bis 23 Jahre sich gut entwickelt, wer stagniert und wer Spielzeit oder eine Leihe braucht.
- **Verträge und Leihen:** Laufzeit, Gehalt, Marktwert, Klauseln, Interessenten und wie es Verliehenen geht.

### Taktiken

- **Übersicht:** Formation und Rollen mit und ohne Ball, Anweisungen für einzelne Spieler und Elfmeterschützen.
- **Beste Elf:** die stärkste Elf für deine Taktik samt Bank. Die Rolle kannst du je Platz ändern.
- **Spielstile:** welche Stile zu deiner Startelf passen, wo deine Taktik schwächelt und was hilft.
- **Spiele:** alle Ergebnisse der Saison, dazu Schlüsselerkenntnisse zu den letzten.
- **Nächster Gegner:** Stärken und Schwächen aus dem Scoutbericht, eine passende Aufstellung mit Begründung und ein Wechselplan für die
  60. und 75. Minute.
- **Rotation:** wer in den nächsten drei bis vier Spielen spielt, pausiert oder früh ausgewechselt werden sollte.
- **Patches:** welche Änderungen aus FM-Updates deine Taktik betreffen.

### Live

- **Laufendes Spiel:** Spielstand, Werte beider Teams, Kondition und Noten, auf Wunsch automatisch aktualisiert. Dazu kommen Vorschläge für
  Wechsel und Anweisungen und was dein Trainerteam rät.
- **Nach dem Abpfiff:** was funktioniert hat, was nicht und ob das Ergebnis verdient war. War „Laufendes Spiel“ dabei offen und auf
  automatisch gestellt, prüft die Seite auch, wie es nach jedem Rat weiterging.

### Kaderplanung

- **Übersicht:** dünn besetzte Positionen heute, in einem und in zwei Jahren, und wer aus dem Verein nachrücken kann.
- **Scouting:** Ergebnisse und Aufträge deiner Scouts und welche Spieler dir helfen würden.
- **Rollenvergleich:** gescoutete Spieler und Spieler deiner Liga gegen deinen Besten in derselben Rolle, auf Wunsch nur im Transferbudget.
- **Spielersuche:** bessere Spieler für einen Platz in deiner Elf, auf Wunsch nur bis zu einem Höchstalter, nach Nation, Attribut, Potenzial oder Vertragsende gefiltert, und weltweit. Bei gescouteten Spielern
  auch Gehaltswunsch, Interesse und Bedenken. Dazu die Werte, nach denen du selbst im Spiel suchen
  kannst.
- **Verkauf:** wer Geld bringen könnte, ohne dass deine beste Elf schwächer wird, und wen du behalten solltest.
- **Anstellung von Mitarbeitern:** Trainer nach Bereich und Zielsternen suchen und sehen, was ein neuer Trainer brächte.

### Training

- **Übersicht:** wer eine Pause oder Spielpraxis braucht und ob dein Trainingsplan genug Erholung lässt.
- **Trainingsplan:** ein Vorschlag für die nächsten vier Wochen, passend zu Spielen, Taktik und Startelf.
- **Individuell:** Trainingsnote, Belastung und Schwerpunkt jedes Spielers.
- **Mentoring:** welche jungen Spieler von wem lernen können.
- **Trainer:** die beste Verteilung deiner Trainer auf die neun Bereiche.

### Verein

- **Übersicht:** was Vorstand und Fans denken, Saisonziele, Zusagen und Anlagen.
- **Finanzen:** Kontostand, Budgets, Prognose, Schulden und offene Klauseln aus früheren Transfers.
- **Tabelle:** ein Klick auf einen Verein zeigt seinen Kader.
- **Liga-Statistiken:** 14 Ranglisten und wo deine Spieler stehen.
- **Saisonrückblick:** deine Saison als Bild zum Speichern und Teilen.
- **Mitarbeiter:** wie gut deine Leute in den wichtigsten Attributen ihres Jobs sind.

### Chat mit Claude oder Codex

Im Chat stellst du Fragen in eigenen Worten, zum Beispiel „Wen soll ich im nächsten Spiel im Sturm bringen?“. Die KI liest dafür in deiner
laufenden Karriere nach und sucht nicht im Web. Sie nennt Teamanweisungen so, wie sie im Taktikmenü stehen. Einiges gibt es nur hier:

- **Transfer- und Leihangebote** mit Gebühr, Gehaltsanteil, Laufzeit, Klauseln und Kaufoption. Im Spiel geprüft haben wir das bisher nur an
  Leihangeboten.
- **Plan gegen den nächsten Gegner**, verglichen mit den Ratschlägen deines Co-Trainers im Spiel, auch zu Gegneranweisungen.
- **Zweite Mannschaft und U19** mit Verträgen, Marktwerten, Einsatzminuten und Fitness.
- **Taktik im Vergleich:** Werte vor und nach einer Umstellung, wie deine Tore und Gegentore entstehen und wie gut die Mannschaft die
  Taktik beherrscht.
- **Zufriedenheit** einzelner Spieler: was sie stört und wie sie ihre Spielzeit sehen.
- **Liga und Pokal:** Spiele und Spieler der Konkurrenz, Werte aller Vereine und die laufende Pokalrunde.

Der Chat ist freiwillig und braucht ein Abo, siehe [Fragen an die KI auf der Seite](#fragen-an-die-ki-auf-der-seite). Du kannst auch
[außerhalb der Seite fragen](#außerhalb-der-seite-fragen).

### Bedienung

- Läuft im eigenen Fenster oder im Browser. Auf dem Mac startet die App „FM CoTrainer“ das Spiel gleich mit.
- Deutsch und Englisch, dazu dreimal anderes Aussehen: Flutlicht, FM hell und FM dunkel.
- Spieler findest du von jeder Seite aus über die Suche oben.

### Gut zu wissen

- Die **weltweite Spielersuche** ersetzt den Filter, den du in der Spielersuche von FM eingestellt hast. Die Seite warnt dich vorher.
- Attribute, die deine Scouts nicht kennen, kennt auch der Co-Trainer nicht. Versteckte Fähigkeitswerte von Spielern zeigt er nicht.
- Der Verlauf der Attribute beginnt mit dem ersten Tag, an dem du den Co-Trainer nutzt. Davor nennt das Spiel nichts.

## Vorbilder und Quellen

Danke an alle, auf deren Arbeit und Ideen der Co-Trainer aufbaut:

| Projekt | Was daher kommt |
|---|---|
| [Kaderkompass](https://github.com/grimmok/Kaderkompass) von grimmok | Trainingsplan und Spielstile: welche Attribute zu welcher Einheit und zu welchem Stil gehören und wie eine Trainingswoche aufgebaut ist, angepasst |
| [MCPFM](https://github.com/FootballManagerMCP/FootballManagerMCP) von Leo Paradowski | der Zugriff auf die Datenschicht des Spiels: Teile des Plugins sind daraus übernommen und angepasst |
| [FMCP 27](https://github.com/jamespheffernan/fmcp27) von jamespheffernan | Vorbild dafür, welche Tools es gibt, kein Code ([Vergleich](docs/tools.md)) |
| [fm-mentor-optimizer](https://github.com/ziwtir/fm-mentor-optimizer) von ziwtir | die Idee, Mentoring-Gruppen vorzuschlagen, kein Code |
| [FootballGPT](https://footballgpt.co/fm) | Ideen für Belastungs-Check, Suchprofile und Patch-Check, keine Texte oder Daten |
| [pywebview](https://pywebview.flowrl.com) von Roman Sirokov | zeigt den Co-Trainer in einem eigenen Fenster, wird beim ersten Start mitgeladen (BSD-Lizenz) |
| [Handbuch der Zweierkette](https://fm.zweierkette.de/handbuch/persoenlichkeit) | Grundlage dafür, welche Persönlichkeiten sich als Mentoren eignen |

Lizenzen und Einzelheiten zu übernommenem Code stehen in der [NOTICE.md](NOTICE.md).

## Aufbau

- `plugin/`: läuft im Spiel, geladen von BepInEx, und beantwortet Anfragen auf `localhost:5127`. Es liest nur, mit einer Ausnahme:
  Für die weltweite Spielersuche stellt es den Filter der Spielersuche im Spiel ein. Dein eigener Filter dort geht dabei verloren,
  die Seite warnt davor.
- `server/`: MCP-Server für Claude und Codex. Er kennt weder Betriebssystem noch Spielinterna außer den Namen der Eigenschaften.
  Dazu gehört die lokale Seite (`web.py`, `page/`), die dieselben Daten ohne KI im eigenen Fenster (`window.py`) oder im Browser zeigt und daraus Aufstellungsvorschläge und dünn besetzte Positionen berechnet (`planning.py`).
  Die Texte der Seite stehen je Sprache in einer JSON-Datei in `page/lang/`. Für eine weitere Sprache `en.json` kopieren,
  übersetzen und in `page/index.html` bei `name="language"` eine Auswahl ergänzen. Die Texte zu Spielupdates stehen in `patches.json`.
- `docs/tools.md`: welche Tools von FMCP 27 auf diesem Weg nachgebaut werden, mit Reihenfolge.

<details>
<summary><b>Alle 66 Tools für Claude und Codex</b></summary>

| Bereich | Tools |
|---|---|
| Überblick | `fm_status`, `fm_check_today`, `fm_get_inbox`, `fm_get_unread_messages`, `fm_get_upcoming` |
| Kader und Spieler | `fm_get_managed_squad`, `fm_get_squad_condition`, `fm_get_season_statistics`, `fm_rate_squad_roles`, `fm_check_talents`, `fm_get_player_development`, `fm_get_player_changes`, `fm_get_player_happiness`, `fm_get_player_record`, `fm_get_squad_contracts`, `fm_get_players_out_on_loan`, `fm_get_other_team` |
| Taktik und nächster Gegner | `fm_get_managed_tactics`, `fm_get_player_instructions`, `fm_get_team_sheet`, `fm_get_penalty_takers`, `fm_get_tactic_effectiveness`, `fm_suggest_styles`, `fm_check_patches`, `fm_get_opponent_report`, `fm_get_staff_tactical_advice`, `fm_suggest_lineup_for_next_match`, `fm_plan_rotation` |
| Spiele | `fm_get_current_match`, `fm_get_matches`, `fm_get_match`, `fm_analyse_match`, `fm_compare_matches`, `fm_get_goal_analysis` |
| Kaderplanung und Transfers | `fm_get_squad_planning`, `fm_get_squad_outlook`, `fm_get_search_profiles`, `fm_get_scouting_results`, `fm_get_recruitment_focuses`, `fm_recommend_players`, `fm_compare_scouted_roles`, `fm_find_sale_candidates`, `fm_get_transfer_offers`, `fm_get_transfer_clauses` |
| Training | `fm_get_managed_training`, `fm_check_workload`, `fm_suggest_training_plan`, `fm_suggest_mentoring_groups` |
| Mitarbeiter | `fm_get_club_staff`, `fm_get_staff_key_attributes`, `fm_get_training_stars`, `fm_suggest_coach_assignments`, `fm_find_coaches`, `fm_estimate_new_coach` |
| Verein | `fm_get_club_finances`, `fm_get_board_view`, `fm_get_club_facilities`, `fm_review_season` |
| Liga und Pokal | `fm_get_league_table`, `fm_get_league_leaders`, `fm_get_league_performance`, `fm_get_rival_squad`, `fm_get_rival_player`, `fm_get_rival_matches`, `fm_get_cups`, `fm_get_competitions` |

</details>

## Installation

Du brauchst keine Programmierkenntnisse, nur etwa 30 Minuten. Unter Windows erledigt ein Doppelklick fast alles, auf dem Mac
kannst du alle Befehle kopieren und einfügen.

- **[Anleitung für den Mac](#installation-auf-dem-mac)**: mit FM 27.2.1 im Spiel geprüft.
- **[Anleitung für Windows](#installation-unter-windows)**: mit FM 27.2.1 über Steam im Spiel geprüft, auch die Einrichtung per
  Doppelklick. Rückmeldungen gern als
  [Issue](https://github.com/hennischd/fm-assistantcoach/issues).

> **Vorher sichern:** Speichere deine Karriere im Spiel unter einem zweiten Namen und probiere den Co-Trainer zuerst damit aus.
> Das Plugin läuft im Spiel mit, ein Fehler darin kann es abstürzen lassen.

Diese Teile richtest du ein:

| Programm | Wofür |
|---|---|
| BepInEx | lädt das Plugin in das Spiel |
| .NET SDK 10 | baut das Plugin passend zu deiner Spielversion |
| uv | startet die Seite des Co-Trainers und lädt das nötige Python selbst |
| Claude Code oder Codex (freiwillig) | beantwortet Fragen im Chat auf der Seite, über dein Claude- oder ChatGPT-Abo |

### Installation auf dem Mac

**Voraussetzungen:** ein Mac mit Apple-Chip (M1 oder neuer), ein aktuelles macOS, FM27 über Steam und etwa 1 GB freier Platz.
Intel-Macs und die Epic-Version unterstützt das BepInEx-Paket nicht.

Mehrere Schritte brauchen das **Terminal**: Cmd + Leertaste drücken, `Terminal` tippen, Enter. Befehl einfügen, wieder Enter.

#### 1. BepInEx in den Spielordner legen

1. Lade das [FM27-Paket für Apple Silicon](https://sortitoutsi.net/content/78080/fm27-bepinex-6-il2cpp-for-macos-apple-silicon-latest-macos-no-game-files-modified)
   und entpacke es per Doppelklick. Es stammt aus der Community, nicht von BepInEx selbst, und ändert laut Autor keine Spieldateien.
2. Öffne in Steam den Spielordner: Rechtsklick auf Football Manager 27 > Verwalten > Lokale Dateien durchsuchen.
3. Ziehe den Ordner `FM27-BepInEx` dort hinein. Er muss direkt neben `fm.app` liegen.
4. Gib das Startskript im Terminal frei:

   ```bash
   G="$HOME/Library/Application Support/Steam/steamapps/common/Football Manager 27/FM27-BepInEx"
   chmod +x "$G/run_fm27_bepinex.sh" && xattr -dr com.apple.quarantine "$G"
   ```

   Keine Ausgabe heißt: Es hat geklappt. Liegt deine Steam-Bibliothek auf einem anderen Laufwerk, ersetze in der ersten Zeile
   den Text zwischen den Anführungszeichen durch den Pfad deines Ordners `FM27-BepInEx`.

#### 2. Steam das Spiel mit BepInEx starten lassen

1. Suche im Finder im Ordner `FM27-BepInEx` die Datei `run_fm27_bepinex.sh`. Rechtsklick, dann die Wahltaste (⌥) halten und
   den Eintrag zum Kopieren des Pfadnamens wählen.
2. Öffne in Steam: Rechtsklick auf Football Manager 27 > Eigenschaften > Allgemein > Startoptionen.
3. Füge den Pfad in Anführungszeichen ein, dahinter ein Leerzeichen und `%command%`. Das sieht dann etwa so aus:

   ```
   "/Users/DEINNAME/Library/Application Support/Steam/steamapps/common/Football Manager 27/FM27-BepInEx/run_fm27_bepinex.sh" %command%
   ```

#### 3. Spiel einmal starten und wieder beenden

Starte FM27 über Steam und warte bis zum Hauptmenü. Beim ersten Mal dauert das einige Minuten, und das Spiel kann wie
eingefroren wirken. Brich es nicht ab und bleib mit dem Internet verbunden: BepInEx erzeugt gerade die Dateien, gegen die das
Plugin gebaut wird. Beende das Spiel danach.

#### 4. .NET SDK und uv installieren

1. Lade das [.NET SDK 10](https://dotnet.microsoft.com/download/dotnet/10.0) in der Spalte „SDK“ für macOS, Installer **Arm64**, und
   installiere es per Doppelklick.
2. Installiere [uv](https://docs.astral.sh/uv/) im Terminal:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. **Schließe das Terminal und öffne es neu**, sonst findet es die neuen Programme nicht. Zum Prüfen:

   ```bash
   dotnet --version
   uv --version
   ```

   Beide Befehle müssen eine Versionsnummer zeigen.

#### 5. Co-Trainer herunterladen und Plugin einbauen

Das Spiel muss dafür beendet sein. Der erste Befehl legt den Ordner `fm-assistantcoach` in deinem Benutzerordner an:

```bash
mkdir -p ~/fm-assistantcoach && curl -fL https://github.com/hennischd/fm-assistantcoach/archive/HEAD.tar.gz | tar -xz --strip-components 1 -C ~/fm-assistantcoach
```

Der zweite baut das Plugin und kopiert es zu BepInEx:

```bash
cd ~/fm-assistantcoach && uv run --no-project scripts/build_plugin.py
```

Am Ende steht dort `Installed … Restart the game to load it.` Weiter geht es mit [Co-Trainer starten](#co-trainer-starten).

### Installation unter Windows

**Voraussetzungen:** Windows 10 oder 11 (64 Bit) und FM27 über Steam. Mit der Epic-Version sollte es gehen, probiert haben wir
es nicht. Bei der Game-Pass-Version berichten Nutzer von Abstürzen mit BepInEx.

1. Lade den Co-Trainer als [ZIP-Datei](https://github.com/hennischd/fm-assistantcoach/archive/refs/heads/main.zip) und öffne sie.
2. Doppelklicke im Ordner darin auf `Installieren.bat`. Warnt Windows vor einer unbekannten Datei, wähle „Weitere Informationen“ und
   „Trotzdem ausführen“ oder „Ausführen“. Die Warnung kommt, weil die Datei aus dem Internet stammt und nicht signiert ist.
3. Drücke Enter und warte. Beim ersten Mal startet dabei das Spiel: Warte bis zum Hauptmenü und beende es wieder, danach geht es
   von selbst weiter. Das kann einige Minuten dauern und wie eingefroren wirken.

Steht dort „Fertig!“, liegt „FM CoTrainer“ auf deinem Desktop. Weiter geht es mit [Co-Trainer starten](#co-trainer-starten). Die
ZIP-Datei kannst du löschen.

`Installieren.bat` startet das PowerShell-Skript [install_windows.ps1](scripts/install_windows.ps1). Es braucht keine
Administratorrechte, lädt nur, was noch fehlt (BepInEx, .NET SDK, uv), jeweils von der offiziellen Quelle, und legt den
Co-Trainer in den Ordner `fm-assistantcoach` in deinem Benutzerordner. Findet es das Spiel nicht über Steam, fragt es nach dem Ordner.

<details>
<summary><b>Lieber alles von Hand einrichten</b></summary>

Mehrere Schritte brauchen die **PowerShell**: Windows-Taste drücken, `PowerShell` tippen, Enter. Befehl einfügen, wieder Enter.
Administratorrechte brauchst du dafür nicht.

#### 1. BepInEx in den Spielordner entpacken

1. Öffne die [Bleeding-Edge-Seite von BepInEx](https://builds.bepinex.dev/projects/bepinex_be) und lade beim obersten Eintrag die
   Datei, die mit `BepInEx-Unity.IL2CPP-win-x64` beginnt. BepInEx 5 und Dateien mit `Mono` oder `x86` im Namen funktionieren nicht.
2. Öffne in Steam den Spielordner: Rechtsklick auf Football Manager 27 > Verwalten > Lokale Dateien durchsuchen.
3. Entpacke den **Inhalt** der ZIP-Datei direkt in diesen Ordner. Neben `fm.exe` liegen danach `BepInEx`, `dotnet`,
   `winhttp.dll` und `doorstop_config.ini`.

Eine Startoption in Steam ist unter Windows nicht nötig.

#### 2. Spiel einmal starten und wieder beenden

Starte FM27 und warte bis zum Hauptmenü. Beim ersten Mal dauert das einige Minuten, und das Spiel kann wie eingefroren wirken.
Brich es nicht ab und bleib mit dem Internet verbunden: BepInEx erzeugt gerade die Dateien, gegen die das Plugin gebaut wird.
Beende das Spiel danach. Im Spielordner gibt es jetzt `BepInEx\interop`.

#### 3. .NET SDK und uv installieren

1. Lade das [.NET SDK 10](https://dotnet.microsoft.com/download/dotnet/10.0) in der Spalte „SDK“ für Windows, Installer **x64**, und
   installiere es per Doppelklick.
2. Installiere [uv](https://docs.astral.sh/uv/) in der PowerShell:

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

3. **Schließe die PowerShell und öffne sie neu**, sonst findet sie die neuen Programme nicht. Zum Prüfen:

   ```powershell
   dotnet --version
   uv --version
   ```

   Beide Befehle müssen eine Versionsnummer zeigen.

#### 4. Co-Trainer herunterladen und Plugin einbauen

Das Spiel muss dafür beendet sein. Die ersten drei Zeilen legen den Ordner `fm-assistantcoach` in deinem Benutzerordner an:

```powershell
mkdir -Force "$HOME\fm-assistantcoach"
curl.exe -fL -o "$HOME\fm-assistantcoach.tar.gz" https://github.com/hennischd/fm-assistantcoach/archive/HEAD.tar.gz
tar.exe -xzf "$HOME\fm-assistantcoach.tar.gz" --strip-components 1 -C "$HOME\fm-assistantcoach"
```

Danach das Plugin bauen und zu BepInEx kopieren:

```powershell
cd "$HOME\fm-assistantcoach"
uv run --no-project scripts/build_plugin.py
```

Am Ende steht dort `Installed … Restart the game to load it.`

</details>

### Co-Trainer starten

**Mac, beim ersten Mal:** Öffne den Ordner `fm-assistantcoach` in deinem Benutzerordner und doppelklicke auf `Co-Trainer.command`. Das
öffnet den Co-Trainer, lädt dafür noch einige Pakete und legt die App „FM CoTrainer“ im Ordner „Programme“ deines Benutzerordners an. Der
Finder zeigt sie dir, am besten ziehst du sie gleich ins Dock.

**Mac, danach:** Klicke auf „FM CoTrainer“ und lade im Spiel deine Karriere. Die App startet FM27 über Steam, wenn es noch nicht läuft, und
öffnet den Co-Trainer in einem eigenen Fenster. Schließt du das Fenster, ist er ganz beendet, das Spiel läuft weiter.
Liegt der Co-Trainer auf einer externen Festplatte, fragt macOS beim ersten Start, ob die App darauf zugreifen darf.

**Mac, Spiel oder Co-Trainer an einem anderen Ort:**

| Was wo liegt | Was passiert |
|---|---|
| FM27 über Steam auf einer anderen Festplatte | „FM CoTrainer“ findet es in allen Bibliotheken, die Steam kennt. Die Festplatte muss angeschlossen sein. Mit einem echten zweiten Laufwerk haben wir das noch nicht getestet. |
| FM27 ohne Steam (Epic oder von Hand kopiert) | Die App findet es nicht und sagt dir das. Die Seite öffnet sich trotzdem, das Spiel startest du selbst. Mit Epic geht der Co-Trainer auf dem Mac nicht, weil das BepInEx-Paket es nicht unterstützt. |
| Der Ordner `fm-assistantcoach` | Er darf überall liegen, auch auf einer anderen Festplatte. Hast du ihn verschoben, doppelklicke dort einmal auf `Co-Trainer.command`. Das legt die App passend neu an. |

`Co-Trainer.command` öffnet nur die Seite und startet das Spiel nicht. Findet die Installation das Spiel nicht, gib ihr den Ordner mit
`--game` an, siehe [Wenn etwas nicht klappt](#wenn-etwas-nicht-klappt).

**Windows:** Starte FM27, lade deine Karriere und doppelklicke auf dem Desktop auf „FM CoTrainer“. Von Hand eingerichtet, doppelklickst du
stattdessen im Ordner `fm-assistantcoach` auf `Co-Trainer.bat`. Lass das schwarze Fenster dahinter offen, solange du den Co-Trainer nutzt.
Schließt du den Co-Trainer, geht es von selbst mit zu, das Spiel läuft weiter.

**Eigenes Fenster oder Browser:** Das wählst du hinter dem Zahnrad unter „Co-Trainer öffnen in“, es gilt ab dem nächsten Start.
Gespeichert wird die Auswahl in der Datei `settings.json` im Ordner `.fm-cotrainer` in deinem Benutzerordner. Du kannst sie auch
von Hand anlegen oder ändern, möglich sind `window` und `browser`:

```json
{"open_in": "browser"}
```

Im Browser beendest du den Co-Trainer auf dem Mac über die App „FM CoTrainer“ im Dock, unter Windows über das schwarze Fenster. Nur den
Browser zu schließen beendet ihn nicht.

Die Seite steht in beiden Fällen auch unter <http://localhost:5128> und ist nur auf deinem Rechner erreichbar.

### Fragen an die KI auf der Seite

Dieser Teil ist freiwillig, alles andere auf der Seite geht ohne KI. Eine der beiden KIs genügt:

| KI | Dafür installieren | Anmelden mit | Zählt auf |
|---|---|---|---|
| Claude | [Claude Code](https://code.claude.com/docs/en/setup) | deinem Claude-Konto | dein Claude-Abo, das kostenlose reicht nicht |
| Codex | [Codex](https://learn.chatgpt.com/docs/codex/cli) | deinem ChatGPT-Konto | dein ChatGPT-Abo, Codex muss darin enthalten sein |

1. Installiere das Programm:
   - Claude Code auf dem Mac, im Terminal: `curl -fsSL https://claude.ai/install.sh | bash`
   - Claude Code unter Windows, in der PowerShell: `irm https://claude.ai/install.ps1 | iex`
   - Codex auf dem Mac, im Terminal: `curl -fsSL https://chatgpt.com/codex/install.sh | sh`
   - Codex unter Windows: nach der [Anleitung von OpenAI](https://learn.chatgpt.com/docs/codex/cli), Reiter „Windows“. Den Chat mit
     Codex haben wir bisher nur auf dem Mac geprüft.
2. Beende den Co-Trainer und starte ihn neu.
3. Wähle auf der Seite hinter dem Zahnrad unter „KI für den Chat“ deine KI. Bei der ersten Frage meldest du dich an, die Seite
   selbst sieht die Anmeldung nicht.

Die KI bekommt nur die Lesewerkzeuge des Co-Trainers, kein Web und keinen Zugriff auf deine Dateien. Deine Fragen und die
Spieldaten, die sie dafür liest, gehen an Anthropic oder OpenAI.

### Wenn etwas nicht klappt

| Was du siehst | Was hilft |
|---|---|
| `Football Manager 27 not found` | Den Spielordner selbst angeben: `uv run --no-project scripts/build_plugin.py --game "<Spielordner>"`. Gemeint ist der Ordner mit `fm.app` oder `fm.exe`. |
| `No BepInEx in …` | BepInEx liegt im falschen Ordner. Auf dem Mac gehört `FM27-BepInEx` neben `fm.app`, unter Windows `BepInEx` neben `fm.exe`. |
| `… has no interop assemblies yet` | Das Spiel lief noch nicht mit BepInEx. Einmal bis zum Hauptmenü starten, auf dem Mac vorher die Startoption prüfen. |
| `The .NET SDK (8 or newer) is missing` | .NET SDK installieren und das Terminal oder die PowerShell neu öffnen. |
| `Can't write …` | Das Spiel läuft noch. Beenden und noch einmal bauen. |
| `Es fehlt noch das Programm uv` | Mac: uv installieren. Windows: auf `Installieren.bat` doppelklicken. |
| Windows: `Installieren.bat` bricht ab | Noch einmal öffnen, Fertiges wird übersprungen. Hilft das nicht, melde es als [Issue](https://github.com/hennischd/fm-assistantcoach/issues) mit einem Bild des Fensters. |
| Die Seite öffnet sich, zeigt aber keine Daten | Läuft das Spiel mit geladener Karriere? <http://localhost:5127/squad> muss den Kader als Text zeigen. Wenn nicht, steht der Grund oft am Ende von `LogOutput.log` im Ordner `BepInEx`. |
| Windows: Der Co-Trainer öffnet sich trotz „Eigenes Fenster“ im Browser | Der Grund steht im schwarzen Fenster. Meist fehlt die [WebView2-Laufzeit](https://developer.microsoft.com/microsoft-edge/webview2/) von Microsoft, die Windows 11 und die meisten Windows 10 schon mitbringen. |
| Das eigene Fenster macht Ärger | In `settings.json` auf `browser` stellen, siehe [Co-Trainer starten](#co-trainer-starten). |
| Mac: Beim Schließen des Fensters erscheint noch eine Meldung | Die App stammt von einer älteren Fassung. Einmal auf `Co-Trainer.command` doppelklicken. |
| Mac: „FM CoTrainer“ meldet einen Fehler oder öffnet keine Seite | Der Grund steht in `~/Library/Logs/FM CoTrainer.log`. Ein Doppelklick auf `Co-Trainer.command` startet die Seite auch ohne die App. |
| Mac: Steam meldet `OS Error 0` | Rosetta installieren, dann Steam neu starten: `softwareupdate --install-rosetta --agree-to-license` |
| Mac: eine Datei „kann nicht geöffnet werden“ | Systemeinstellungen > Datenschutz & Sicherheit, dort „Dennoch öffnen“ wählen. |
| Windows: BepInEx startet nicht mehr | Der Virenschutz kann `winhttp.dll` in Quarantäne verschoben haben. Im Verlauf nachsehen und die Datei wiederherstellen, wenn du sie von der offiziellen Seite hast. |

### Aktualisieren

Welche Version bei dir läuft, steht unten auf der Seite. Nenn sie bitte, wenn du einen Fehler meldest.

- **Windows:** Spiel und Co-Trainer beenden und im Ordner `fm-assistantcoach` in deinem Benutzerordner auf `Installieren.bat`
  doppelklicken. Das gilt für neue Fassungen und nach einem Spielupdate. Deine gespeicherten Verläufe bleiben erhalten.
- **Mac, nach einem Spielupdate:** Spiel einmal bis zum Hauptmenü starten, beenden und das Plugin neu bauen (letzter Befehl der
  Installation).
- **Mac, neue Fassung des Co-Trainers:** Spiel und Co-Trainer beenden, dann die Befehle zum Herunterladen und Bauen aus deiner
  Anleitung noch einmal ausführen. Deine gespeicherten Verläufe bleiben erhalten.

### Entfernen

- **Mac:** Startoption in Steam leeren, den Ordner `FM27-BepInEx` aus dem Spielordner löschen und „FM CoTrainer“ aus dem Ordner
  „Programme“ in deinem Benutzerordner.
- **Windows:** Im Spielordner `BepInEx`, `dotnet`, `winhttp.dll`, `doorstop_config.ini` und `.doorstop_version` löschen,
  dazu „FM CoTrainer“ auf dem Desktop.
- **Beide:** `fm-assistantcoach` und `.fm-cotrainer` in deinem Benutzerordner löschen.

Nutzt du BepInEx auch für andere Mods, lösche statt BepInEx nur den Ordner `BepInEx/plugins/CoTrainer`.

### Außerhalb der Seite fragen

Du kannst den Co-Trainer auch in der Claude-App, der ChatGPT-App oder im Terminal nutzen. Was du dafür wo einträgst, zeigt die
Seite hinter dem Zahnrad unter „Was stelle ich wo ein?“, schon mit den Pfaden deines Rechners zum Kopieren. Im Terminal sind
es diese Befehle, der erste für Claude Code, der zweite für Codex:

```
claude mcp add fm-cotrainer -- uv run --directory "<Ordner dieses Repos>/server" fm-cotrainer
codex mcp add fm-cotrainer -- uv run --directory "<Ordner dieses Repos>/server" fm-cotrainer
```

uv darf auch neben diesem Repo unter `tools/uv/` liegen, dann bleiben seine Dateien dort.

### Was gespeichert wird

Deine Auswahl „eigenes Fenster oder Browser“ steht in `settings.json` im Ordner `.fm-cotrainer`. Unter Windows legt dort auch das eigene
Fenster seine Daten ab, im Unterordner `window`.

Für den Verlauf der Attribute merkt sich der Co-Trainer die Werte deines Kaders je Spieldatum im Ordner `.fm-cotrainer` in
deinem Benutzerordner (anderer Ort: Umgebungsvariable `COTRAINER_DATA`). Dort liegt auch dein Gespräch mit jeder KI, bis
du ein neues beginnst. Claude Code und Codex bewahren ihre Gespräche zusätzlich in ihren eigenen Ordnern auf.

Im selben Ordner merkt er sich den Verlauf deiner Spiele, wenn du währenddessen „Live > Laufendes Spiel“ offen hast: Zwischenstände, deine
Anweisungen, Ratschläge und Wechsel der letzten 80 Spiele. Daraus prüft „Live > Nach dem Abpfiff“ die Ratschläge, denn nach dem Spiel gibt
FM27 sie über unsere Abfragen nicht mehr her. Die Datei beginnt mit `matches-`, du kannst sie jederzeit löschen.

## Nur geprüfte Lesezugriffe

Auch reine Lesezugriffe können im Spiel etwas verstellen. Beobachtet haben wir das vermutlich zweimal: bei der Personensuche
und bei einem fremden Team als Kontext `team`. Deshalb beantworten Plugin und Server nur, was in
`server/src/cotrainer/reads.json` steht. Nennt das Spiel ein fremdes Team als das eigene, liest der Server nichts mehr.
Die Mitarbeitersuche ist eine
bewusste Ausnahme: Die Trainersuche liest sie live und immer nur mit ihrem eigenen Typ, das blieb bisher ohne Folgen.
Neue Lesezugriffe nur mit einer Kopie des Spielstands ausprobieren. Dafür gibt es in der Konfiguration des Plugins
den Schalter `AllowUncheckedReads`.

## Entwickeln

```
dotnet build plugin/CoTrainer.Plugin -p:UseGameStubs=true    # Übersetzen ohne Spiel, gegen Platzhalter
cd server && uv run pytest                                   # Server gegen eine nachgestellte Brücke testen
```

Die Platzhalter in `plugin/GameStubs` beweisen nur, dass der Code in sich stimmt. Ob das Spiel die Funktionen wirklich so
anbietet, zeigt erst ein Bau gegen die echten Dateien, die BepInEx beim ersten Spielstart erzeugt. Diese stammen aus dem Spiel und gehören nicht ins Repo.

### FM27 für Tests selbst starten

```
python3 scripts/teststart.py install             # einmal bei beendetem Spiel, nach jedem Spielupdate wieder
python3 scripts/teststart.py run -- <Testbefehl>  # starten, Spielstand laden, testen, prüfen, beenden
```

Geladen wird der Spielstand, den das Spiel den letzten nennt. Mit `--save "<Dateiname ohne .fm>"` nimmt das Skript einen bestimmten und
merkt ihn sich für die nächsten Starts, `--save ""` stellt wieder auf den letzten um. Unter Windows heißt der Aufruf
`uv run --no-project python scripts/teststart.py …`.

Ein eigenes kleines Plugin (`plugin/CoTrainer.TestStart`) bedient dafür die Menüs des Spiels, wie man es selbst tun würde. Es wird
nicht mitinstalliert und tut bei normalen Starts nichts. Das Skript speichert nie. Es rührt ein Spiel, das jemand anders gestartet
hat, nicht an und beendet sein eigenes nur, wenn sich Karriere, Datum und Spielstände seit dem Laden nicht geändert haben.

### Versionen

Die Version hat drei Zahlen, zum Beispiel 1.2.3: Neue Funktionen erhöhen die mittlere, reine Fehlerbehebungen die letzte. Die
erste steigt, wenn Nutzer nach dem Update etwas umstellen müssen oder wenn ein großer Schritt fertig ist, wie bei 2.0.0. Weil die Installation immer den neuesten Stand lädt, bringt
jeder Pull Request, von dem Nutzer etwas merken, seine Version gleich mit:

1. Neue Version in `server/src/cotrainer/__init__.py` bei `__version__` eintragen. Ist eine neue FM-Version im Spiel geprüft, dort
   auch `TESTED_GAME` ändern.
2. Nur wenn sich etwas in `plugin/` oder an `reads.json` geändert hat: dieselbe Version auch bei `PLUGIN_VERSION` und in
   `plugin/CoTrainer.Plugin/Plugin.cs` eintragen. Nur dann bittet die Seite um ein neues Plugin.
3. In `CHANGELOG.md` oben einen Abschnitt für die Version ergänzen. Tests prüfen, dass die Angaben zusammenpassen.
4. Nach dem Mergen auf GitHub ein Release `v1.2.3` mit diesem Abschnitt als Text anlegen.

## Lizenz

Copyright (c) 2026 Henning Dillenberger. Der CoTrainer ist Open Source unter der [MIT-Lizenz](LICENSE): Du darfst ihn nutzen,
ändern, weitergeben und auch verkaufen, solange der Copyright-Hinweis und der Lizenztext dabeibleiben. Der CoTrainer kommt
ohne jede Gewährleistung.

Übernommener Code und die Schriften der Seite behalten ihre eigenen Lizenzen, siehe [NOTICE.md](NOTICE.md).
