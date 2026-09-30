#!/usr/bin/env bash
# Clears and regenerates Doxygen documentation into docs/Doxygen/html.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

rm -rf "$PROJECT_DIR/docs/Doxygen/html"
cd "$PROJECT_DIR"
doxygen Doxyfile
