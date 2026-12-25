#!/bin/bash
# The Mac app "FM CoTrainer": a click on it starts the game and the page, without a Terminal window.
#   app.sh create   builds the app into ~/Applications, unless the right one is already there (Co-Trainer.command does this)
#   app.sh start    what the app runs: the game through Steam if it isn't running, then the page
#   app.sh page     only the page
#   app.sh problem  why the page ended, for the app to show
# Has to run on the bash 3.2 that macOS brings.
here="$(cd "$(dirname "$0")" && pwd)" || exit 1
repo="$(cd "$here/../.." && pwd)"
app="$HOME/Applications/FM CoTrainer.app"
log="$HOME/Library/Logs/FM CoTrainer.log"

create() {
  local data="${COTRAINER_DATA:-$HOME/.fm-cotrainer}" work escaped
  local built_from="$data/mac-app.applescript"  # tells whether the app fits this folder and this version
  work="$(mktemp -d)" || return 1
  escaped="$(printf '%s' "$repo" | sed 's/[\\"]/\\&/g')"
  { printf 'property repo : "%s"\n' "$escaped"; cat "$here/app.applescript"; } > "$work/app.applescript"
  if [ -d "$app" ] && cmp -s "$work/app.applescript" "$built_from"; then
    rm -rf "$work"
    return 0
  fi
  local new="$work/FM CoTrainer.app"
  local info="$new/Contents/Info.plist"
  if osacompile -s -o "$new" "$work/app.applescript" &&
    cp "$here/icon.icns" "$new/Contents/Resources/applet.icns" &&
    plutil -replace CFBundleIdentifier -string com.github.hennischd.fm-cotrainer "$info" &&
    plutil -replace CFBundleName -string "FM CoTrainer" "$info"; then
    # Newer versions of macOS add their own icon here, which would win over ours.
    rm -f "$new/Contents/Resources/Assets.car"
    plutil -remove CFBundleIconName "$info" 2>/dev/null
    if codesign --force --sign - "$new" &&
      # Read-only, or the app saves its variables in there when it ends and breaks its signature.
      chmod a-w "$new/Contents/Resources/Scripts/main.scpt" && mkdir -p "$HOME/Applications" "$data" &&
      rm -rf "$app" && mv "$new" "$app" && cp "$work/app.applescript" "$built_from"; then
      rm -rf "$work"
      echo "Neu: die App „FM CoTrainer“. Sie startet Spiel und Seite zusammen, ohne dieses Fenster."
      echo "Der Finder zeigt sie gerade. Zieh sie ins Dock oder such sie mit Cmd + Leertaste."
      open -R "$app"
      return 0
    fi
  fi
  rm -rf "$work"
  echo "Die App „FM CoTrainer“ ließ sich nicht anlegen. Die Seite startet trotzdem."
  return 1
}

start_game() {
  local steam="$HOME/Library/Application Support/Steam" library manifest id
  # The plugin answers there; a game without it is found by its name.
  if nc -z localhost 5127 2>/dev/null || pgrep -f "Football Manager 27/fm.app/" >/dev/null; then return; fi
  while IFS= read -r library; do
    for manifest in "$library"/steamapps/appmanifest_*.acf; do
      if grep -q '"installdir"[[:space:]]*"Football Manager 27"' "$manifest" 2>/dev/null; then
        id="${manifest##*appmanifest_}"
        open "steam://rungameid/${id%.acf}"
        return
      fi
    done
  done < <(printf '%s\n' "$steam"; sed -n 's/^[[:space:]]*"path"[[:space:]]*"\(.*\)".*/\1/p' "$steam/steamapps/libraryfolders.vdf" 2>/dev/null)
  echo "Football Manager 27 über Steam nicht gefunden, bitte selbst starten."
  # In the background: the page opens meanwhile.
  osascript - >/dev/null 2>&1 <<'EOF' &
tell me to activate
display dialog "FM27 nicht über Steam gefunden, bitte starte es selbst. Liegt es auf einer externen Festplatte, schließ sie vorher an." & return & return & "Couldn't find FM27 through Steam, please start it yourself. If it is on an external disk, connect that first." with title "FM CoTrainer" buttons {"OK"} default button 1 with icon note
EOF
}

page() {
  # An app gets a bare PATH. The chat looks for Claude Code and Codex on it, so take the one the Terminal has.
  local path
  path="$(perl -e 'alarm 10; exec @ARGV' "${SHELL:-/bin/zsh}" -ilc 'printf "\nPATH=%s\n" "$PATH"' </dev/null 2>/dev/null | sed -n 's/^PATH=//p' | tail -1)"
  [ -n "$path" ] && export PATH="$path"
  . "$here/uv.sh"
  cd "$repo/server" || exit 1
  exec "$uv" run fm-cotrainer-page  # exec: the app ends the page through this process
}

problem() {
  echo "Die Seite des Co-Trainers wurde beendet. Das steht im Protokoll:"
  echo
  tail -n 5 "$log"
}

case "$1" in
  create) create ;;
  start) start_game; page ;;
  page) page ;;
  problem) problem ;;
  *) echo "app.sh create|start|page|problem"; exit 2 ;;
esac
