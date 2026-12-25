# Sourced with $repo set: finds uv and puts it into $uv.

# uv darf neben dem Repo unter tools/ liegen, dann bleiben auch seine Dateien dort.
tools="$(dirname "$repo")/tools"
if [ -x "$tools/uv/uv" ]; then
  uv="$tools/uv/uv"
  export UV_CACHE_DIR="$tools/uv-cache" UV_PYTHON_INSTALL_DIR="$tools/uv-python"
else
  # Per Doppelklick gestartet fehlen oft die Ordner, in die uv sich installiert.
  PATH="$PATH:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin"
  uv="$(command -v uv)"
fi
if [ -z "$uv" ]; then
  echo "Es fehlt noch das Programm uv: https://docs.astral.sh/uv/"
  exit 1
fi
