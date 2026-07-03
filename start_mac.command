#!/bin/bash
# PDCA4Future - Doppelklick-Starter fuer macOS.
# Beim ersten Start dauert es laenger (uv installiert Python + Pakete).

# Ins Verzeichnis dieser Datei wechseln (egal von wo doppelgeklickt)
cd "$(dirname "$0")" || exit 1

# uv finden (Standard-Installationspfade von uv beruecksichtigen)
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

# uv installieren, falls noch nicht vorhanden
if ! command -v uv >/dev/null 2>&1; then
  echo "uv wird installiert ..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

# Abhaengigkeiten sicherstellen (erzeugt .venv passend fuer macOS) und App starten
uv sync
uv run streamlit run main.py
