#!/usr/bin/env bash
# Structural class diagrams (inheritance, composition, aggregation) per subsystem via pyreverse.
# Signal/slot connections are runtime wiring (.connect() calls), not structure, and do not
# appear in these diagrams.
#
# Requires: pyreverse (ships with pylint, e.g. via `python startup.py --dev`) and Graphviz `dot`
#           on PATH.
# Usage:    scripts/generate_uml.sh   (callable from any directory)
#           pyreverse is taken from $PYREVERSE if set, else from the project's .venv, else from
#           PATH.
# Output:   docs/uml/ (created if missing), per subsystem:
#             classes_<sub>.{dot,svg,png}         overview, class names only
#             classes_<sub>_detail.{dot,svg,png}  with attributes and methods
#           The .dot files are the generated source; svg/png are rendered from them unchanged.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
OUT="$PROJECT_DIR/docs/uml"

VENV_TOOL="$PROJECT_DIR/.venv/bin/pyreverse"
if [[ -z "${PYREVERSE:-}" ]]; then
    if [[ -x "$VENV_TOOL" ]]; then PYREVERSE="$VENV_TOOL"; else PYREVERSE="pyreverse"; fi
fi

mkdir -p "$OUT"
cd "$PROJECT_DIR"

# One run per subsystem: a whole-package diagram is too wide to read, and class attributes like
# input_type/output_type show up as bogus aggregations there.
for sub in managers connectors processors ui; do
    # -f ALL: relations run through private attributes (self._x), PUB_ONLY would drop them.
    # Also needed with -k, although --help says -k disables -f: without it the overview has no edges.
    # -k: class names only, no attributes/methods in the boxes.
    # -p: project name, becomes the file name suffix (classes_<name>.dot).
    "$PYREVERSE" -o dot -f ALL -k -p "$sub" -d "$OUT" "ppc/$sub"
    "$PYREVERSE" -o dot -f ALL    -p "${sub}_detail" -d "$OUT" "ppc/$sub"
done

# Render via Graphviz instead of pyreverse -o svg/png: one pyreverse run per variant, both formats.
for f in "$OUT"/classes_*.dot; do
    dot -Tsvg "$f" -o "${f%.dot}.svg"
    dot -Tpng "$f" -o "${f%.dot}.png"
done

# pyreverse always writes a package diagram as well; not used.
rm -f "$OUT"/packages_*.dot
