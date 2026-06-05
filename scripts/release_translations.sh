#!/usr/bin/env bash
# Kompiliert alle .ts-Dateien in translations/ zu .qm-Dateien.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_LRELEASE="$PROJECT_DIR/.qtcreator/Python_3_12_3venv/bin/pyside6-lrelease"

cd "$PROJECT_DIR"
for ts in translations/*.ts; do
    "$VENV_LRELEASE" "$ts"
done
