#!/usr/bin/env bash
# Kompiliert alle .ts-Dateien in translations/ zu .qm-Dateien.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_LRELEASE="$SCRIPT_DIR/.qtcreator/Python_3_12_3venv/bin/pyside6-lrelease"

cd "$SCRIPT_DIR"
for ts in translations/*.ts; do
    "$VENV_LRELEASE" "$ts"
done
