#!/bin/bash
# Doppelklick auf dem Mac: öffnet die Seite des Co-Trainers. Das Fenster offen lassen, solange du sie nutzt.
# Legt beim ersten Mal auch die App „FM CoTrainer“ an, die danach ohne dieses Fenster startet (scripts/mac/app.sh).
repo="$(cd "$(dirname "$0")" && pwd)" || exit 1
/bin/bash "$repo/scripts/mac/app.sh" create
. "$repo/scripts/mac/uv.sh"
cd "$repo/server" && "$uv" run fm-cotrainer-page
