#!/usr/bin/env bash
# Clears and regenerates Doxygen documentation.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DOXY_DIR="$PROJECT_DIR/docs/Doxygen"

rm -rf "$DOXY_DIR/html" "$DOXY_DIR/latex"
cd "$DOXY_DIR"
doxygen Doxyfile
