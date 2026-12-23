# Fremder Code

Die Dateien in `plugin/CoTrainer.Plugin`, die mit „Adapted from MCPFM“ beginnen, sind gekürzt und angepasst aus
[MCPFM](https://github.com/FootballManagerMCP/FootballManagerMCP) übernommen (Stand e1fe946, 15.12.2026), ebenso die
Abfragesprache von `/get` und die Namen der Spieleigenschaften. Auch welche Schritte die
Spielersuche einstellen (`Writes/PlayerSearch.cs`), stammt daher. MCPFM steht unter der MIT-Lizenz, Copyright (c) 2026
Leo Paradowski, siehe [licenses/MCPFM-LICENSE.txt](licenses/MCPFM-LICENSE.txt).

Der Trainingsplan (`server/src/cotrainer/schedule.py`) übernimmt aus
[Kaderkompass](https://github.com/grimmok/Kaderkompass), angepasst und nach Python übertragen, welche Attribute zu welcher
Einheit gehören und wie eine Trainingswoche aufgebaut ist. Die Spielstile (`server/src/cotrainer/styles.py`) übernehmen
daraus, angepasst, welcher Stil von welchen Positionen welche Attribute verlangt. Kaderkompass steht unter der MIT-Lizenz, Copyright (c) 2026
grimmok, siehe [licenses/Kaderkompass-LICENSE.txt](licenses/Kaderkompass-LICENSE.txt).

Aus [FMCP 27](https://github.com/jamespheffernan/fmcp27) ist kein Code übernommen, weil dort keine Lizenz angegeben ist.
`docs/tools.md` nennt nur die Namen seiner Tools zum Vergleich.

Die Schriften der Seite (`server/src/cotrainer/page/*.woff2`) stehen unter der SIL Open Font License 1.1:
Figtree, Copyright 2022 The Figtree Project Authors, siehe [licenses/Figtree-OFL.txt](licenses/Figtree-OFL.txt),
Bricolage Grotesque, Copyright 2022 The Bricolage Grotesque Project Authors, siehe
[licenses/BricolageGrotesque-OFL.txt](licenses/BricolageGrotesque-OFL.txt), und Rubik, Copyright 2015 The Rubik Project
Authors, siehe [licenses/Rubik-OFL.txt](licenses/Rubik-OFL.txt).
Das Stadionbild ist selbst gezeichnet, von `scripts/draw_stadium.py`.
