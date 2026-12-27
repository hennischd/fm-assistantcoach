# Welche FMCP-27-Tools wir über die Schnittstelle nachbauen

FMCP 27 hat 195 Tools. **91 davon kommen über die Datenschicht des Spiels infrage**, und nur die stehen hier. Übernommen
wird die Funktion, kein Code (siehe [NOTICE](../NOTICE.md)).

| Stand | Bedeutung | Anzahl |
|---|---|---|
| gebaut | es gibt ein Tool dafür | 59 |
| teilweise | gebaut, aber mit weniger Umfang als bei FMCP 27 | 24 |
| offen | noch nicht gebaut oder noch nicht im Spiel zu prüfen | 0 |
| gesperrt | Lesen würde im Spiel etwas verstellen oder eine Eingabe brauchen | 3 |
| bewusst nicht | freie Abfragen oder solche, die etwas zum Bearbeiten öffnen könnten | 5 |

Alle Abfragen hinter den gebauten Tools sind im Spiel geprüft (FM 27.2.1, Mac, 23.12.2026): Verein, Team und Aufstellung
blieben unverändert.

## Stufe 0: Prototyp

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_status` | gebaut | Version, Karriere, Verein, Datum |
| `fm_get_managed_squad` | gebaut | Kader mit Position, Fitness, Moral, Note |
| `fm_get_save` | teilweise | Manager, Verein, Datum über `fm_status`; Speicherzähler fehlt |
| `fm_ui_read` | bewusst nicht | freie Abfragen sind gesperrt, nur Lesezugriffe aus `reads.json` sind erlaubt |
| `fm_ui_schema` | bewusst nicht | freie Abfragen sind gesperrt, nur Lesezugriffe aus `reads.json` sind erlaubt |
| `fm_coverage` | bewusst nicht | freie Abfragen sind gesperrt, nur Lesezugriffe aus `reads.json` sind erlaubt |

## Stufe 1: Taktik und Spiele

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_managed_tactics` | gebaut | Mentalität, Stil, Formation, Teamanweisungen, drei Taktikplätze |
| `fm_get_managed_in_possession_positions` | gebaut |  |
| `fm_get_managed_tactical_assignments` | gebaut | Positionen und Rollen in beiden Phasen |
| `fm_get_managed_player_instructions` | gebaut | `fm_get_player_instructions`, getrennt nach eigenen und durch die Rolle vorgegebenen |
| `fm_get_managed_team_sheet` | gebaut | Startelf und Bank, `fm_get_team_sheet` |
| `fm_find_fixtures` | gebaut | eigene Spiele in `fm_get_matches`, Ligavereine in `fm_get_rival_matches` |
| `fm_get_fixture` | gebaut |  |
| `fm_get_match` | gebaut | Mannschafts- und Spielerwerte, Tore, Aufstellung mit Rollen, Schlüsselerkenntnisse; dazu eigene Auswertung `fm_analyse_match` |
| `fm_compare_live_match_windows` | gebaut | `fm_compare_matches`: zwei Gruppen von Spielen nebeneinander |
| `fm_report_retained_shot_quality` | teilweise | in `fm_compare_matches`: xG je Schuss und Tore gegenüber xG, keine einzelnen Schüsse |
| `fm_compare_team_league_performance` | gebaut | `fm_get_league_performance`: Schnitt je Ligaspiel für alle Vereine |
| `fm_get_current_match` | gebaut | laufendes Spiel: Stand, Zeit, Werte, Aufstellung, Ratschläge des Trainerteams, eigene Vorschläge für Wechsel und Anweisungen |
| `fm_get_current_match_player_physical` | gebaut | in `fm_get_current_match`: Kondition je Spieler |
| `fm_get_next_match_squad` | gebaut | `fm_get_upcoming` und `fm_get_team_sheet` |

## Stufe 2: Training und Zustand

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_managed_training` | gebaut | Plan dieser und der nächsten Woche |
| `fm_get_player_individual_training` | gebaut | Fokus, Intensität, Note, Belastung |
| `fm_get_player_status` | gebaut | Statussymbole des Spielers |
| `fm_get_player_injury_status` | gebaut | Verletzung und Risiko |
| `fm_get_player_injury_return_estimates` | teilweise | kürzeste verbleibende Ausfallzeit ab heute |
| `fm_get_player_morale` | gebaut |  |
| `fm_get_squad_happiness` | gebaut | je Spieler über `fm_get_player_happiness` |
| `fm_get_player_concern_history` | teilweise | nur aktuelle Sorgen in `fm_get_player_happiness` |
| `fm_get_player_playing_time` | gebaut | Erwartung und Vergleich mit der Zusage, in `fm_get_player_happiness` |
| `fm_get_player_bans` | gebaut | Sperren |
| `fm_get_player_international_duty` | teilweise | wer mit einer Berufung rechnet; wer gerade weg ist, war beim Prüfen nicht zu sehen |

## Stufe 3: Spieler und Suche

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_player` | teilweise | eigener Kader mit Füßen, Eigenschaften, Sternen und Positionen (`fm_get_player_development`), Spieler der eigenen Liga und gescoutete |
| `fm_get_manager_visible_attributes` | teilweise | eigener Kader, Spieler der eigenen Liga (`fm_get_rival_player`); bei gescouteten Spielern gehen sie in `fm_recommend_players` ein |
| `fm_get_current_player_statistics` | gebaut | `fm_get_season_statistics` und `fm_get_player_record`; vor dem ersten Pflichtspiel stand überall 0 |
| `fm_get_player_statistics_history` | gebaut | `fm_get_player_record`: je Saison und je Verein |
| `fm_get_player_match_form` | gebaut | `fm_get_player_record`: Note je Spiel |
| `fm_get_contract_terms` | gebaut | `fm_get_squad_contracts`, nur eigene Spieler |
| `fm_get_contract_wage_steps` | gebaut | jährliche Erhöhung, Aufstieg und Abstieg in `fm_get_squad_contracts` |
| `fm_get_loan_contract` | gebaut | `fm_get_squad_contracts` und `fm_get_players_out_on_loan` |
| `fm_get_managed_player_contract_expiry` | gebaut | `fm_get_squad_contracts` |
| `fm_get_managed_shortlists` | gesperrt | die Merkliste liegt in der Spielersuche, deren Lesen im Spiel etwas verstellen kann |
| `fm_get_player_assessments` | gebaut | `fm_get_scouting_results`: Berichte der Scouts mit Sternen, Stärken, Schwächen und Interesse |
| `fm_query_save_players` | teilweise | weltweite Suche nach einer Position, nur auf der Seite; sie ersetzt den Filter der Spielersuche im Spiel |
| `fm_find_save_players` | teilweise | eigener Kader, Vereine der eigenen Liga und die gescouteten Spieler |
| `fm_find_players` | teilweise | wie oben; Empfehlungen je Platz der Taktik in `fm_recommend_players` |
| `fm_query_transfer_offers` | teilweise | `fm_get_transfer_offers`: offene Angebote mit Gebühr, Gehaltsanteil, Laufzeit, Klauseln und Optionen; geprüft an zwei Leihangeboten, Ablöseangebote und eigene noch nicht gesehen |
| `fm_report_simultaneous_bench_cover` | gebaut | `fm_get_squad_planning`: Ersatz für alle Positionen gleichzeitig |

## Scouts und Empfehlungen

Eigener Wunsch: `fm_recommend_players` vergleicht für jeden Platz der Taktik die gescouteten Spieler (Sterne des Spiels für die
Rolle) und die Spieler der eigenen Liga (Schlüsselattribute) mit dem jetzigen Spieler. `fm_get_recruitment_focuses` zeigt die
Aufträge der Scouts. Weltweit sucht nur die Seite (Kaderplanung > Spielersuche), weil dabei der Filter im Spiel verloren geht.

Ebenfalls eigener Wunsch: `fm_rate_squad_roles` bewertet den eigenen Kader je Rolle mit einem Index von 0 bis 100, und
`fm_compare_scouted_roles` stellt gescoutete Spieler oder die eigene Liga dem eigenen Besten in derselben Rolle gegenüber. Der
Index ist ein Richtwert des Co-Trainers: Attribute (wichtige der Rolle doppelt) und halb so stark Sterne ergeben den Grundwert,
Saisonnote und Training verschieben ihn um wenige Punkte. Was fehlt, bleibt außen vor. Versteckte Fähigkeitswerte fließen nicht ein (`server/src/cotrainer/ratings.py`).

Ebenfalls eigener Wunsch: `fm_get_squad_outlook` zeigt je Position der Taktik, wer in ein bis zwei Jahren durch Vertrag, Leihe
oder Alter wegfällt und wer aus dem Verein nachrücken kann. Altersgrenzen und Entwicklung sind unsere eigenen Faustregeln
(`server/src/cotrainer/outlook.py`).

Ebenfalls eigener Wunsch: `fm_check_talents` zeigt, welche Spieler bis 23 Jahre sich gut entwickeln, wer stagniert und wer
Spielzeit oder eine Leihe braucht. Grundlage sind die gespeicherten Attribute, die Pfeile im Spiel, Minuten und Sterne. Ab wann etwas
zählt, sind unsere eigenen Faustregeln (`server/src/cotrainer/talents.py`).

Ebenfalls eigener Wunsch: `fm_plan_rotation` plant für die nächsten drei bis vier Spiele, wer spielt und wer pausiert, aus Minuten,
Kondition, Abstand und Bedeutung der Spiele. Alle Grenzen sind unsere eigenen Faustregeln (`server/src/cotrainer/rotation.py`).

Ebenfalls eigener Wunsch: `fm_find_sale_candidates` zeigt, wer Geld bringen könnte, ohne dass die beste Elf schwächer wird, wer den
Platz übernimmt und wer bleiben sollte. Grundlage sind Marktwert, Vertrag, Rollenindex und Kaderplanung. Alle Grenzen sind unsere
eigenen Faustregeln (`server/src/cotrainer/sales.py`).

Ebenfalls eigener Wunsch: `fm_review_season` fasst die Saison zusammen, auch als Zwischenstand: Tabelle, Bilanz, beste Spieler und wer
sich verbessert hat. Die Seite zeichnet daraus ein Bild zum Teilen (`server/src/cotrainer/recap.py`, `page/recap.js`). Ab wann eine
Note oder eine Verbesserung zählt, sind unsere eigenen Faustregeln.

Ebenfalls eigener Wunsch: `fm_suggest_mentoring_groups` schlägt Mentoring-Gruppen vor, aus Persönlichkeit, Hierarchie und
sozialer Gruppe, so wie das Spiel sie anzeigt. Die Gewichtung ist unsere eigene Faustregel. Ein Spieler kann nur in einer Gruppe sein: Die Vorschläge ersetzen die jetzigen
Gruppen, und das Tool nennt, wer dafür wo heraus muss.

## Danach: Mitarbeiter vergleichen

Eigener Wunsch, kein Tool von FMCP 27. Frage: Gibt es bessere Kandidaten für meine Mitarbeiter?

- Eigene Mitarbeiter mit Aufgabe, Vertrag und sichtbaren Attributen lesen (`fm_get_club_staff`, aus Stufe 5 vorgezogen).
- Kandidaten: `fm_find_coaches` sucht Trainer für einen Trainingsbereich, auch mit Zielsternen. Gelesen werden die Vereine
  der eigenen Liga und die Mitarbeitersuche samt Vereinslosen. Im Spiel geprüft: 5485 Leute in knapp einer Minute, Team,
  Aufstellung und Suche blieben unverändert.
- Die Mitarbeitersuche (`HumanPersonSearch`) wird nur mit `Type:2` gelesen. Nach Abfragen mit verschiedenen Typen zeigte sie
  im Spiel einmal Spieler statt Mitarbeiter. Für die Spielersuche ist `Type:1` dazugekommen, danach zeigte die
  Mitarbeitersuche weiter Mitarbeiter (geprüft am 23.12.2026). Alle anderen Typen sind gesperrt, und damit auch die Merkliste.

## Stufe 4: Liga und Gegner

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_league_table` | gebaut | Tabelle der eigenen Liga |
| `fm_get_standings` | gebaut | `fm_get_league_table` |
| `fm_get_competition` | gebaut | `fm_get_competitions`: eigene Wettbewerbe und spielbare Ligen |
| `fm_find_competitions` | gebaut | wie oben |
| `fm_get_competition_stages` | teilweise | Liga in `fm_get_league_table`, laufende Pokalrunde in `fm_get_cups` |
| `fm_get_competition_teams` | teilweise | Liga und laufende Pokalrunde |
| `fm_get_competition_registrations` | bewusst nicht | Lesen könnte eine Bearbeitung der Meldeliste öffnen |
| `fm_get_league_scorers` | gebaut | `fm_get_league_leaders`: Tore, Vorlagen und zwölf weitere Ranglisten |
| `fm_rank_league_players` | gebaut | in `fm_get_league_leaders` |
| `fm_get_league_player_statistics` | gebaut | in `fm_get_league_leaders`, je Rangliste höchstens 100 Spieler |
| `fm_get_team_squad` | gebaut | `fm_get_rival_squad` für die eigene Liga, mit Marktwert |
| `fm_query_team_players` | gebaut | wie oben |
| `fm_get_club_squads` | gebaut | `fm_get_other_team`: zweite Mannschaft und U19 mit Sternen, Rollen, Attributen, Verträgen, Marktwerten, Leihen und Fitness |
| `fm_get_fixture_rules` | gebaut | nächstes Spiel, in `fm_get_upcoming` |
| `fm_get_fixture_player_checks` | teilweise | Regeln ja; ob der Kader sie erfüllt, lässt das Spiel offen |
| `fm_get_player_ucl_registration` | bewusst nicht | wie die Meldeliste |

## Stufe 5: Verein

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_club_finances` | gebaut | Kontostand, Budgets, Einnahmen, Ausgaben, Prognose, Schulden |
| `fm_check_transfer_budget` | gebaut | in `fm_get_club_finances` |
| `fm_check_wage_budget` | gebaut | in `fm_get_club_finances` |
| `fm_get_club_committed_wage_spending` | gebaut | in `fm_get_club_finances` |
| `fm_get_club_debt_obligations` | gebaut | in `fm_get_club_finances` |
| `fm_get_club_transfer_debt_obligations` | teilweise | offene Raten in `fm_get_transfer_clauses` |
| `fm_get_club_transfer_payment_schedule` | teilweise | Raten mit Restzahl und Monaten in `fm_get_transfer_clauses`, kein eigener Plan |
| `fm_get_club_contingent_transfer_clauses` | gebaut | `fm_get_transfer_clauses` |
| `fm_get_club_sell_on_transfer_clauses` | gebaut | `fm_get_transfer_clauses` |
| `fm_get_wage_contributions` | gebaut | bei Leihen, in `fm_get_players_out_on_loan` und `fm_get_squad_contracts` |
| `fm_get_club_staff` | gebaut |  |
| `fm_get_staff` | gebaut |  |
| `fm_query_club_staff` | gebaut | von uns gefiltert |
| `fm_query_club_staff_contracts` | gebaut | Vertragsende je Mitarbeiter, in `fm_get_club_staff` |
| `fm_query_club_staff_wages` | gebaut | Gehalt je Mitarbeiter, in `fm_get_club_staff` |
| `fm_get_club_staff_responsibilities` | teilweise | nur einzelne: Nachwuchs und Elfmeter; die ganze Liste gibt es nur als Debug-Eigenschaft |
| `fm_get_club_current_staff_responsibilities` | teilweise | wie oben |
| `fm_find_staff` | teilweise | eigener Verein, eigene Liga und die Mitarbeitersuche, so wie sie im Spiel gefiltert ist |
| `fm_find_clubs` | teilweise | Vereine der eigenen Liga |
| `fm_find_national_teams` | gesperrt | nur über das Suchfeld, dafür müsste man im Spiel etwas eintragen |
| `fm_get_club_facilities` | gebaut | Training, Nachwuchs, Stadion, Mannschaften |
| `fm_get_club_vision` | teilweise | `fm_get_board_view`: Ziel dieser und der letzten Saison, die ganze Liste antwortet nicht |
| `fm_get_club_vision_progress` | teilweise | Einschätzung des Vorstands als Text, die Zahlen sind ungeklärte Codes |
| `fm_get_board_confidence` | gebaut | `fm_get_board_view` |
| `fm_get_inbox` | teilweise | `fm_get_inbox` und `fm_get_unread_messages`: Titel und Absender, bei gelesenen Nachrichten auch der Text |
| kein Gegenstück | gebaut | `fm_get_staff_tactical_advice`: Ratschläge des Co-Trainers im Spiel zur Taktik und zu Gegneranweisungen samt den gesetzten |
| `fm_get_calendar` | teilweise | `fm_get_upcoming`: diese Woche und die nächsten fünf Spiele |
| `fm_get_managed_penalty_takers` | gebaut | `fm_get_penalty_takers` |
| `fm_get_ui_screen` | teilweise | Gegnerbericht, Tor- und Vorlagenanalyse, Taktik-Wirkung; Standardanalyse war leer |

## Was wegfällt

Die übrigen 104 Tools bauen wir nicht nach:

- **Einzelne Ereignisse und Laufwege aus Spielen** (Pass-, Schuss- und Flankenlisten, Bewegungsdaten): Für diese Rohdaten
  ist kein Weg über die Schnittstelle bekannt. Taucht einer auf, kommen sie dazu.
- **Gespeicherte Spielstände von der Festplatte** (`fm_get_saved_…`, `fm_find_saved_…`): brauchen das Spiel gar nicht, also
  auch nicht seine Schnittstelle.
- **SQL über die ganze Datenbank und Speicherzugriff** (`fm_db_…`, `fm_native_…`, `fm_search_text`): lesen den Speicher.
- **Stammdaten ohne Nutzen für den Co-Trainer** (Städte, Wetter, Sprachen, Medien, Währungen, Stadien, Auszeichnungen).
- **Sonderfälle** wie die UEFA- und Premier-League-Altersregeln, Torbilder und das Ändern der Trainingsintensität.

## Bewusst offen: Lesen, das etwas im Spiel verstellt

Das weltweite Suchfeld liefert erst Treffer, wenn man vorher etwas im Spiel einträgt. Der Co-Trainer nutzt es nicht.

Die Filter der Spielersuche stellt er ein, wenn du auf der Seite „Auch weltweit suchen“ wählst. Das ist die einzige Stelle,
an der er etwas im Spiel verändert. Das Plugin nimmt dafür nur eine Position entgegen und lehnt die Suche während eines Spiels
ab. Der vorher eingestellte Filter geht verloren: Das Zurücksetzen des Spiels hat im Test 6 statt 24 Spieler ergeben.
