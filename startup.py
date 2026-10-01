# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief First-time setup for a fresh clone, on Linux, macOS and Windows alike: create a
## virtual environment, install PPC into it and compile the Qt translations (.ts -> .qm).
##
## Usage:
##   python startup.py              # venv in .venv, pip install -e ., compile .qm
##   python startup.py --dev        # same, with the dev extras (pytest, pyright, ...)
##   python startup.py --qm-only    # only recompile translations/*.ts with the venv's lrelease
##
## Standard library only — it has to run before any dependency is installed. If started from
## an already active virtual environment, that one is used instead of creating .venv.

from __future__ import annotations  # keeps the version check below reachable on Python < 3.10

import argparse
import io
import os
import subprocess
import sys
import venv
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_VENV = PROJECT_DIR / ".venv"
TRANSLATIONS_DIR = PROJECT_DIR / "translations"
MIN_PYTHON = (3, 12)  ##< Mirrors requires-python in pyproject.toml.
_WINDOWS = os.name == "nt"  ##< venv layout and executable suffix differ on Windows.


## @brief Directory holding a venv's executables — "Scripts" on Windows, "bin" elsewhere.
def venv_bin_dir(venv_dir: Path) -> Path:
    return venv_dir / ("Scripts" if _WINDOWS else "bin")


## @brief A venv's Python interpreter.
def venv_python(venv_dir: Path) -> Path:
    return venv_bin_dir(venv_dir) / ("python.exe" if _WINDOWS else "python")


## @brief The venv this script is running in, or None when run by a system interpreter.
def active_venv() -> Path | None:
    return Path(sys.prefix) if sys.prefix != sys.base_prefix else None


## @brief Every translation source, sorted for a stable output order.
def translation_sources(translations_dir: Path = TRANSLATIONS_DIR) -> list[Path]:
    return sorted(translations_dir.glob("*.ts"))


## @brief The lrelease console script PySide6 installs into a venv, or None if missing.
def find_lrelease(venv_dir: Path) -> Path | None:
    name = "pyside6-lrelease.exe" if _WINDOWS else "pyside6-lrelease"
    candidate = venv_bin_dir(venv_dir) / name
    return candidate if candidate.is_file() else None


def _run(cmd: list[str | Path]) -> None:
    print("  $ " + " ".join(str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, cwd=PROJECT_DIR)


## @brief Create the venv unless it exists already; return its directory.
def ensure_venv(venv_dir: Path) -> Path:
    if venv_python(venv_dir).is_file():
        print(f"[1/3] Using existing virtual environment {venv_dir}")
    else:
        print(f"[1/3] Creating virtual environment {venv_dir}")
        venv.EnvBuilder(with_pip=True).create(venv_dir)
    return venv_dir


## @brief pip install -e . (or .[dev]) into the venv.
def install(venv_dir: Path, dev: bool) -> None:
    print("[2/3] Installing PPC and its dependencies")
    _run([venv_python(venv_dir), "-m", "pip", "install", "--upgrade", "pip"])
    _run([venv_python(venv_dir), "-m", "pip", "install", "-e", ".[dev]" if dev else "."])


## @brief Compile every translations/*.ts next to itself as .qm.
## @return False if lrelease is missing (PySide6 not installed in that venv).
def compile_translations(venv_dir: Path) -> bool:
    print("[3/3] Compiling translations")
    lrelease = find_lrelease(venv_dir)
    if lrelease is None:
        print(f"  pyside6-lrelease not found in {venv_bin_dir(venv_dir)} — "
              "is PySide6 installed there? Run without --qm-only first.", file=sys.stderr)
        return False
    for ts in translation_sources():
        _run([lrelease, ts, "-qm", ts.with_suffix(".qm")])
    return True


def main(argv: list[str] | None = None) -> int:
    # Keep our step lines in order with the subprocesses' output when piped to a file/CI log.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description="First-time setup for Plot, Process & Control.")
    parser.add_argument("--dev", action="store_true",
                        help="also install the dev extras (pytest, pytest-qt, pytest-cov, pyright)")
    parser.add_argument("--qm-only", action="store_true",
                        help="only recompile translations/*.ts to .qm")
    parser.add_argument("--venv", type=Path, default=None,
                        help=f"virtual environment to use or create (default: the active one, "
                             f"else {DEFAULT_VENV.name})")
    args = parser.parse_args(argv)

    if sys.version_info < MIN_PYTHON:
        print(f"Python {'.'.join(map(str, MIN_PYTHON))}+ required, this is "
              f"{sys.version.split()[0]}.", file=sys.stderr)
        return 1

    venv_dir = (args.venv or active_venv() or DEFAULT_VENV).resolve()
    try:
        if not args.qm_only:
            ensure_venv(venv_dir)
            install(venv_dir, args.dev)
        if not compile_translations(venv_dir):
            return 1
    except subprocess.CalledProcessError as e:
        print(f"Setup step failed (exit code {e.returncode}).", file=sys.stderr)
        return e.returncode or 1

    if not args.qm_only:
        print(f"\nDone. Start PPC with:\n  {venv_python(venv_dir)} main.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
