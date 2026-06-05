#!/usr/bin/env bash
# Liest alle Projektdateien aus pyproject.toml und führt pyside6-lupdate aus.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_LUPDATE="$PROJECT_DIR/.qtcreator/Python_3_12_3venv/bin/pyside6-lupdate"
PYPROJECT="$PROJECT_DIR/pyproject.toml"

# Dateien aus [tool.pyside6-project] files = [...] extrahieren
FILES=$(python3 -c "
import tomllib, os
with open('$PYPROJECT', 'rb') as f:
    data = tomllib.load(f)
files = data['tool']['pyside6-project']['files']
print(' '.join(files))
")

cd "$PROJECT_DIR"
"$VENV_LUPDATE" $FILES \
    -ts translations/de.ts \
       translations/en.ts \
       translations/nl.ts
