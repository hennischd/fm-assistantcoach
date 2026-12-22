# Welche FMCP-27-Tools wir über die Schnittstelle nachbauen

FMCP 27 hat 195 Tools. **91 davon kommen über die Datenschicht des Spiels infrage**, und nur die stehen hier. Übernommen
wird die Funktion, kein Code (siehe [NOTICE](../NOTICE.md)).

| Stand | Bedeutung | Anzahl |
|---|---|---|
| bekannt | MCPFM liest dieselben Daten schon so, oder wir berechnen sie aus solchen | 52 |
| teilweise | geht, aber mit weniger Umfang als bei FMCP 27 | 20 |
| zu prüfen | das Spiel zeigt es an, den Namen der Eigenschaft müssen wir noch finden | 19 |

Alle Einstufungen beruhen auf dem Lesen des Codes von MCPFM und FMCP 27. Im Spiel bestätigt (FM 27.2.1, Mac) sind bisher `fm_status`,
`fm_get_managed_squad`, `fm_get_managed_tactics` (samt Positionen und Rollen), `fm_find_fixtures` (als `fm_get_matches`, eigene
Spiele), `fm_get_match`, `fm_get_managed_training`, `fm_get_player_individual_training`, `fm_get_player_status`,
`fm_get_player_injury_status`, `fm_get_player_morale`, `fm_get_squad_happiness`, `fm_get_player_playing_time`,
`fm_get_player_bans`, `fm_get_club_staff`, `fm_get_staff` und `fm_find_staff`.

## Stufe 0: Prototyp

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_status` | bekannt | Version, Karriere, Verein, Datum |
| `fm_get_managed_squad` | bekannt | Kader mit Position, Fitness, Moral, Note |
| `fm_get_save` | teilweise | Manager, Verein, Datum über `fm_status`; Speicherzähler fehlt |
| `fm_ui_read` | bekannt | bewusst nicht als Tool: nur Lesezugriffe aus `reads.json` sind erlaubt |
| `fm_ui_schema` | bekannt | über `/schema` und `/catalog` der Brücke |
| `fm_coverage` | teilweise | über `/catalog` der Brücke: zeigt, ob es einen Wert gibt |

## Stufe 1: Taktik und Spiele

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_managed_tactics` | bekannt | Mentalität, Stil, Formation, Teamanweisungen, drei Taktikplätze |
| `fm_get_managed_in_possession_positions` | bekannt |  |
| `fm_get_managed_tactical_assignments` | bekannt | Positionen und Rollen in beiden Phasen |
| `fm_get_managed_player_instructions` | bekannt |  |
| `fm_get_managed_team_sheet` | bekannt | Startelf und Bank |
| `fm_find_fixtures` | teilweise | eigene Mannschaft und Ligateams, nicht der ganze Weltkalender |
| `fm_get_fixture` | bekannt |  |
| `fm_get_match` | bekannt | Mannschafts- und Spielerwerte, Tore, Aufstellung mit Rollen |
| `fm_compare_live_match_windows` | bekannt | `fm_compare_matches`: zwei Gruppen von Spielen nebeneinander |
| `fm_report_retained_shot_quality` | teilweise | in `fm_compare_matches`: xG je Schuss und Tore gegenüber xG, keine einzelnen Schüsse |
| `fm_compare_team_league_performance` | teilweise | von uns berechnet aus den Saisonwerten |
| `fm_get_current_match` | bekannt | laufendes Spiel: Stand, Zeit, Taktik |
| `fm_get_current_match_player_physical` | bekannt | Kondition im laufenden Spiel |
| `fm_get_next_match_squad` | bekannt | nächstes Spiel und Kader |

## Stufe 2: Training und Zustand

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_managed_training` | bekannt | Plan dieser und der nächsten Woche |
| `fm_get_player_individual_training` | bekannt | Fokus, Intensität, Note, Belastung |
| `fm_get_player_status` | bekannt | Statussymbole des Spielers |
| `fm_get_player_injury_status` | bekannt | Verletzung und Risiko |
| `fm_get_player_injury_return_estimates` | teilweise | kürzeste erwartete Ausfallzeit; ob ab Verletzung oder ab heute, ist offen |
| `fm_get_player_morale` | bekannt |  |
| `fm_get_squad_happiness` | bekannt | je Spieler über `fm_get_player_happiness` |
| `fm_get_player_concern_history` | zu prüfen |  |
| `fm_get_player_playing_time` | bekannt | Erwartung und Vergleich mit der Zusage, in `fm_get_player_happiness` |
| `fm_get_player_bans` | bekannt | Sperren |
| `fm_get_player_international_duty` | zu prüfen |  |

## Stufe 3: Spieler und Suche

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_player` | bekannt | Profil, so weit die Scouts es kennen |
| `fm_get_manager_visible_attributes` | bekannt | Attribute mit Scouting-Nebel, genau so gewünscht |
| `fm_get_current_player_statistics` | bekannt | Saisonwerte |
| `fm_get_player_statistics_history` | zu prüfen | frühere Saisons |
| `fm_get_player_match_form` | zu prüfen |  |
| `fm_get_contract_terms` | bekannt | Laufzeit, Gehalt; Details nur für eigene Spieler |
| `fm_get_contract_wage_steps` | zu prüfen |  |
| `fm_get_loan_contract` | teilweise | Leihverein und Ende |
| `fm_get_managed_player_contract_expiry` | bekannt |  |
| `fm_get_managed_shortlists` | bekannt | zurzeit gesperrt, liegt in der Spielersuche |
| `fm_get_player_assessments` | bekannt | Scoutberichte und Sterne |
| `fm_query_save_players` | teilweise | über die Spielersuche, zurzeit gesperrt (siehe „Mitarbeiter vergleichen“) |
| `fm_find_save_players` | teilweise | eigener Kader und Ligateams; Listen zurzeit gesperrt, weltweit nur über das Suchfeld |
| `fm_find_players` | teilweise | wie oben |
| `fm_query_transfer_offers` | zu prüfen |  |
| `fm_report_simultaneous_bench_cover` | bekannt | `fm_get_squad_planning`: Ersatz für alle Positionen gleichzeitig |

## Danach: Mitarbeiter vergleichen

Eigener Wunsch, kein Tool von FMCP 27. Frage: Gibt es bessere Kandidaten für meine Mitarbeiter?

- Eigene Mitarbeiter mit Aufgabe, Vertrag und sichtbaren Attributen lesen (`fm_get_club_staff`, aus Stufe 5 vorgezogen).
- Kandidaten: `fm_find_coaches` sucht Trainer für einen Trainingsbereich, auch mit Zielsternen. Gelesen werden die Vereine
  der eigenen Liga und die Mitarbeitersuche samt Vereinslosen. Im Spiel geprüft: 5485 Leute in knapp einer Minute, Team,
  Aufstellung und Suche blieben unverändert.
- Die Mitarbeitersuche (`HumanPersonSearch`) wird nur mit `Type:2` gelesen. Nach Abfragen mit verschiedenen Typen zeigte sie
  im Spiel Spieler statt Mitarbeiter. Andere Typen sind deshalb gesperrt, und damit auch die Spielersuche und die Merkliste.

## Stufe 4: Liga und Gegner

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_league_table` | bekannt |  |
| `fm_get_standings` | bekannt |  |
| `fm_get_competition` | teilweise | spielbare Ligen und eigene Wettbewerbe |
| `fm_find_competitions` | teilweise | wie oben |
| `fm_get_competition_stages` | bekannt |  |
| `fm_get_competition_teams` | bekannt |  |
| `fm_get_competition_registrations` | bekannt | eigene Meldeliste |
| `fm_get_league_scorers` | bekannt |  |
| `fm_rank_league_players` | teilweise | je Statistik die besten 100 |
| `fm_get_league_player_statistics` | teilweise | wie oben |
| `fm_get_team_squad` | bekannt | auch Gegner, mit Scouting-Nebel |
| `fm_query_team_players` | bekannt | von uns gefiltert |
| `fm_get_club_squads` | zu prüfen | weitere Mannschaften des Vereins |
| `fm_get_fixture_rules` | zu prüfen |  |
| `fm_get_fixture_player_checks` | zu prüfen |  |
| `fm_get_player_ucl_registration` | teilweise | über die Meldeliste |

## Stufe 5: Verein

| Tool bei FMCP 27 | Stand | Umfang bei uns |
|---|---|---|
| `fm_get_club_finances` | bekannt |  |
| `fm_check_transfer_budget` | bekannt | von uns berechnet |
| `fm_check_wage_budget` | bekannt | von uns berechnet |
| `fm_get_club_committed_wage_spending` | bekannt |  |
| `fm_get_club_debt_obligations` | bekannt |  |
| `fm_get_club_transfer_debt_obligations` | teilweise | Summe, nicht jede Rate |
| `fm_get_club_transfer_payment_schedule` | zu prüfen |  |
| `fm_get_club_contingent_transfer_clauses` | bekannt | Transferklauseln |
| `fm_get_club_sell_on_transfer_clauses` | bekannt |  |
| `fm_get_wage_contributions` | zu prüfen |  |
| `fm_get_club_staff` | bekannt |  |
| `fm_get_staff` | bekannt |  |
| `fm_query_club_staff` | bekannt | von uns gefiltert |
| `fm_query_club_staff_contracts` | bekannt | Vertragsende je Mitarbeiter, in `fm_get_club_staff` |
| `fm_query_club_staff_wages` | bekannt | Gehalt je Mitarbeiter, in `fm_get_club_staff` |
| `fm_get_club_staff_responsibilities` | zu prüfen |  |
| `fm_get_club_current_staff_responsibilities` | zu prüfen |  |
| `fm_find_staff` | teilweise | eigener Verein, eigene Liga und die Mitarbeitersuche, so wie sie im Spiel gefiltert ist |
| `fm_find_clubs` | teilweise | Ligateams; weltweit nur über das Suchfeld |
| `fm_find_national_teams` | teilweise | nur über das Suchfeld |
| `fm_get_club_facilities` | zu prüfen |  |
| `fm_get_club_vision` | zu prüfen |  |
| `fm_get_club_vision_progress` | zu prüfen |  |
| `fm_get_board_confidence` | zu prüfen |  |
| `fm_get_inbox` | bekannt |  |
| `fm_get_calendar` | zu prüfen |  |
| `fm_get_managed_penalty_takers` | zu prüfen |  |
| `fm_get_ui_screen` | teilweise | einzelne Bildschirme als eigene Abfragen: Data Hub, Medizin, Gegnerbericht |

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

Das weltweite Suchfeld und die Filter der Spielersuche liefern erst Treffer, wenn man vorher etwas im Spiel einträgt. Das ist
kein Eingriff in den Spielstand, aber auch kein reines Lesen. Bis das entschieden ist, liest der Co-Trainer nur, was im
Spiel eingestellt ist.
