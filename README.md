# FM CoTrainer

Ein eigener Co-Trainer für Football Manager 27. Er liest die laufende Karriere über die Datenschicht, aus der das Spiel seine
Bildschirme füllt, nicht aus dem Arbeitsspeicher. Dadurch gilt der Scouting-Nebel des Spiels auch hier.

**Stand: Prototyp.** Der Kader lässt sich so aus dem laufenden Spiel lesen, geprüft mit FM 27.2.1 auf dem Mac.

| | macOS (Apple Silicon) | Windows |
|---|---|---|
| Plugin | liest den Kader in FM 27.2.1 | im Spiel ungetestet, kein Testgerät vorhanden |
| Server | automatische Tests | automatische Tests |

## So sieht es aus

![Startseite mit Startelf, Aufstellungsvorschlägen und Spielern, die eine Pause brauchen](docs/screenshots/start.webp)

| Taktik und Spiele | Training |
|---|---|
| ![Taktik mit und ohne Ball](docs/screenshots/taktik.webp) | ![Belastung der Spieler und Trainingswoche](docs/screenshots/training.webp) |
| **Kaderplanung** | **Mitarbeiter** |
| ![Dünn besetzte Positionen](docs/screenshots/kaderplanung.webp) | ![Mitarbeiter nach den wichtigsten Attributen eines Jobs](docs/screenshots/mitarbeiter.webp) |

Das Aussehen lässt sich umschalten, hier „FM hell“:

![Startseite im hellen Aussehen](docs/screenshots/fm-hell.webp)

Die Bilder zeigen die lokale Seite mit gespeicherten Daten aus einer FM27-Karriere. Der Name des Cheftrainers ist ersetzt.

## Aufbau

- `plugin/`: läuft im Spiel, geladen von BepInEx, und beantwortet nur lesende Anfragen auf `localhost:5127`.
- `server/`: MCP-Server für Claude und Codex. Er kennt weder Betriebssystem noch Spielinterna außer den Namen der Eigenschaften.
  Dazu gehört die lokale Seite (`web.py`, `page/`), die dieselben Daten ohne KI im Browser zeigt und daraus Aufstellungsvorschläge und dünn besetzte Positionen berechnet (`planning.py`).
  Die Texte der Seite stehen je Sprache in einer JSON-Datei in `page/lang/`. Für eine weitere Sprache `en.json` kopieren,
  übersetzen und in `page/index.html` bei `name="language"` eine Auswahl ergänzen. Die Texte zu Spielupdates stehen in `patches.json`.
- `docs/tools.md`: welche Tools von FMCP 27 auf diesem Weg nachgebaut werden, mit Reihenfolge.

Tools bisher: `fm_status`, `fm_get_managed_squad`, `fm_get_managed_tactics`, `fm_get_matches`, `fm_get_match`,
`fm_compare_matches`, `fm_get_squad_planning`, `fm_get_penalty_takers`, `fm_get_squad_contracts`, `fm_get_players_out_on_loan`,
`fm_get_player_record`, `fm_get_club_finances`, `fm_get_transfer_clauses`, `fm_get_board_view`, `fm_get_club_facilities`,
`fm_get_league_table`, `fm_get_rival_squad`, `fm_get_upcoming`, `fm_get_unread_messages`,
`fm_get_scouting_results`, `fm_recommend_players`, `fm_get_recruitment_focuses`, `fm_get_opponent_report`, `fm_get_goal_analysis`,
`fm_get_tactic_effectiveness`, `fm_get_team_sheet`, `fm_get_season_statistics`, `fm_get_rival_player`, `fm_get_rival_matches`,
`fm_get_league_performance`, `fm_get_cups`, `fm_get_competitions`, `fm_get_other_team`, `fm_get_inbox`, `fm_suggest_mentoring_groups`,
`fm_get_managed_training`, `fm_suggest_training_plan`, `fm_get_squad_condition`, `fm_get_player_development`, `fm_get_player_happiness`, `fm_get_player_changes`,
`fm_get_club_staff`, `fm_get_staff_key_attributes`, `fm_get_training_stars`, `fm_estimate_new_coach`, `fm_suggest_coach_assignments`, `fm_find_coaches`,
`fm_check_workload`, `fm_check_patches`, `fm_get_search_profiles`.

## Einrichten

Vorher den Spielstand kopieren und nur mit der Kopie testen. Das Plugin läuft im Spiel mit, ein Fehler darin kann es
abstürzen lassen.

1. **BepInEx installieren.**
   - macOS: [FM27-Paket für Apple Silicon](https://sortitoutsi.net/content/78080/fm27-bepinex-6-il2cpp-for-macos-apple-silicon-latest-macos-no-game-files-modified),
     ein Paket aus der Community, nicht von BepInEx selbst. Es ändert laut Autor keine Spieldateien. Die
     Steam-Startoption steht in der Anleitung dort.
   - Windows: [BepInEx 6 Bleeding Edge](https://builds.bepinex.dev/projects/bepinex_be), `Unity.IL2CPP-win-x64`, in den Ordner mit `fm.exe` entpacken.
2. **Spiel einmal starten**, bis zum Hauptmenü, und wieder beenden. Dabei erzeugt BepInEx die Dateien, gegen die das Plugin gebaut wird.
3. **Plugin bauen und installieren** (braucht das [.NET SDK](https://dotnet.microsoft.com/download) ab Version 8 und Python ab 3.9, wie es macOS mitbringt):

   ```
   python3 scripts/build_plugin.py
   ```

   Findet das Skript das Spiel nicht, den Ordner mit `--game "<Ordner>"` angeben. Unter Windows heißt der Befehl `python` statt `python3`.
4. **Spiel starten und Karriere laden.** Zum Prüfen <http://localhost:5127/squad> im Browser öffnen: Dort steht der Kader als JSON.
5. **Server in Claude Code oder Codex eintragen**, wenn du auch außerhalb der Seite fragen willst (braucht [uv](https://docs.astral.sh/uv/), das ein passendes Python selbst lädt):

   ```
   claude mcp add fm-cotrainer -- uv run --directory "<Ordner dieses Repos>/server" fm-cotrainer
   codex mcp add fm-cotrainer -- uv run --directory "<Ordner dieses Repos>/server" fm-cotrainer
   ```

   Für die Claude-App stattdessen unter Einstellungen > Developer > Edit Config eintragen und die App neu starten. Findet
   sie `uv` nicht, den vollen Pfad angeben:

   ```json
   {"mcpServers": {"fm-cotrainer": {"command": "uv", "args": ["run", "--directory", "<Ordner dieses Repos>/server", "fm-cotrainer"]}}}
   ```
6. **Seite im Browser öffnen**, bei laufendem Spiel: Doppelklick auf `Co-Trainer.command` (Mac) oder `Co-Trainer.bat`
   (Windows). Das Fenster dabei offen lassen. Beides braucht [uv](https://docs.astral.sh/uv/), entweder installiert oder neben
   diesem Repo unter `tools/uv/`. Im Terminal geht es auch so:

   ```
   uv run --directory "<Ordner dieses Repos>/server" fm-cotrainer-page
   ```

   Die Seite läuft unter <http://localhost:5128> und ist nur auf diesem Rechner erreichbar.

   Fragen beantwortet eine KI direkt auf der Seite. Welche, stellst du dort hinter dem Zahnrad unter „KI für den Chat“ ein:

   | KI | Dafür installieren | Anmelden mit | Zählt auf |
   | --- | --- | --- | --- |
   | Claude | [Claude Code](https://claude.com/claude-code) | deinem Claude-Konto | dein Claude-Abo |
   | Codex | [Codex](https://learn.chatgpt.com/docs/codex/cli) | deinem ChatGPT-Konto | dein ChatGPT-Abo |

   Die Seite startet das Programm im Hintergrund, nur mit den Lesewerkzeugen des Co-Trainers, ohne Web und ohne Zugriff auf
   deine Dateien. Beim ersten Mal meldest du dich dort an, die Seite selbst sieht die Anmeldung nicht. Deine Fragen und die
   Spieldaten, die die KI dafür liest, gehen an Anthropic oder OpenAI. Hinter dem Zahnrad zeigt „Was stelle ich wo ein?“ auch
   die Einträge für die Claude-App, die ChatGPT-App und das Terminal, schon mit den Pfaden deines Rechners.

Nach einem Spielupdate Schritt 2 und 3 wiederholen.

Für den Verlauf der Attribute merkt sich der Co-Trainer die Werte deines Kaders je Spieldatum im Ordner `.fm-cotrainer` in
deinem Benutzerordner (anderer Ort: Umgebungsvariable `COTRAINER_DATA`). Dort liegt auch dein Gespräch mit jeder KI, bis
du ein neues beginnst. Claude Code und Codex bewahren ihre Gespräche zusätzlich in ihren eigenen Ordnern auf.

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
anbietet, zeigt erst ein Bau gegen die echten Dateien aus Schritt 2. Diese stammen aus dem Spiel und gehören nicht ins Repo.

## Lizenz

Copyright (C) 2026 Henning Dillenberger. Der CoTrainer ist Open Source unter der [GNU GPL, Version 3](LICENSE): Du darfst ihn
nutzen, ändern und weitergeben. Wer ihn oder eine geänderte Fassung weitergibt, muss auch den Quellcode unter der GPL
anbieten. Eine [Zusatzerlaubnis](LICENSE-EXCEPTION.md) erlaubt es, das Plugin mit dem geschlossenen Spiel zu verbinden. Der
CoTrainer kommt ohne jede Gewährleistung.

Übernommener Code und die Schriften der Seite behalten ihre eigenen Lizenzen, siehe [NOTICE.md](NOTICE.md).
