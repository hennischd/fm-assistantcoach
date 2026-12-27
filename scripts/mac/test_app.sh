#!/bin/bash
# Builds the Mac app from a folder with an awkward name, starts it and quits it. Only for the CI: it writes into the user's folder.
set -e
[ -n "$CI" ] || { echo "Only for the CI."; exit 1; }
root="$(cd "$(dirname "$0")/../.." && pwd)"
app="$HOME/Applications/FM CoTrainer.app"
log="$HOME/Library/Logs/FM CoTrainer.log"
copy="$(mktemp -d)/Henning's \"FM\" Größe"
mkdir -p "$copy"
(cd "$root" && git archive HEAD) | tar -x -C "$copy"

answers() { curl -fs -m 5 -o /dev/null http://localhost:5128/; }
wait_for() {  # <seconds> <command>
  local i
  for ((i = 0; i < $1; i++)); do if "${@:2}"; then return 0; fi; sleep 1; done
  echo "Gave up waiting: ${*:2}"; cat "$log" || true; pgrep -fl CoTrainer || true
  return 1
}
gone() { ! answers; }
ended() { ! pgrep -f "FM CoTrainer.app/Contents/MacOS" >/dev/null; }

mkdir -p "$HOME/Library/Application Support/Steam/steamapps"  # a Steam without the game
/bin/bash "$copy/scripts/mac/app.sh" create
codesign --verify --strict "$app"
before="$(stat -f %i "$app")"
/bin/bash "$copy/scripts/mac/app.sh" create
[ "$before" = "$(stat -f %i "$app")" ] || { echo "Built again without need"; exit 1; }

open "$app"
wait_for 180 answers
echo "The page answers."
grep "bitte selbst starten" "$log"
in_window() { [ "$(/bin/bash "$copy/scripts/mac/app.sh" place)" = window ]; }
wait_for 60 in_window
# The window has an icon of its own in the Dock, so the app gives up its one.
app_hidden() { lsappinfo info -only ApplicationType com.github.hennischd.fm-cotrainer | grep -q UIElement; }
wait_for 30 app_hidden
lsappinfo list | grep -i -B1 -A6 "python\|cotrainer" || true
screencapture -x "${RUNNER_TEMP:-/tmp}/app.png" || true
# Without a language in its environment, like the app: does osascript still read umlauts from its input?
[ "$(printf 'return length of "schließ"' | env -i /usr/bin/osascript -)" = 7 ] || { echo "Umlauts in the window are garbled."; exit 1; }
pgrep -x osascript >/dev/null || { echo "No window says that the game is missing."; exit 1; }
osascript -e 'tell application id "com.github.hennischd.fm-cotrainer" to quit'
wait_for 30 gone
wait_for 30 ended
codesign --verify --strict "$app"
echo "Quitting the app ended the page."

open "$app"
wait_for 60 in_window
osascript -e 'tell application "System Events" to click (first button of window 1 of (first process whose unix id is '"$(lsof -ti tcp:5128 -sTCP:LISTEN)"') whose subrole is "AXCloseButton")'
wait_for 30 gone
wait_for 30 ended
echo "Closing the window ended the app."
