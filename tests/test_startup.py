# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for startup.py — path resolution and step control, no venv/pip/lrelease run.

from pathlib import Path

import pytest

import startup


@pytest.mark.parametrize("windows, bin_dir, python", [
    (True, "Scripts", "python.exe"),
    (False, "bin", "python"),
])
def test_venv_paths_per_platform(monkeypatch, windows, bin_dir, python):
    monkeypatch.setattr(startup, "_WINDOWS", windows)
    assert startup.venv_bin_dir(Path("v")) == Path("v") / bin_dir
    assert startup.venv_python(Path("v")) == Path("v") / bin_dir / python


def test_translation_sources_are_the_ts_files_sorted(tmp_path):
    for name in ("nl.ts", "de.ts", "de.qm", "notes.txt"):
        (tmp_path / name).touch()
    assert startup.translation_sources(tmp_path) == [tmp_path / "de.ts", tmp_path / "nl.ts"]


def test_find_lrelease_only_when_present(tmp_path):
    assert startup.find_lrelease(tmp_path) is None
    bin_dir = startup.venv_bin_dir(tmp_path)
    bin_dir.mkdir()
    lrelease = bin_dir / ("pyside6-lrelease.exe" if startup._WINDOWS else "pyside6-lrelease")
    lrelease.touch()
    assert startup.find_lrelease(tmp_path) == lrelease


def test_compile_translations_writes_each_qm_next_to_its_ts(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "find_lrelease", lambda venv_dir: Path("lrelease"))
    monkeypatch.setattr(startup, "translation_sources", lambda: [tmp_path / "de.ts", tmp_path / "en.ts"])
    calls = []
    monkeypatch.setattr(startup, "_run", calls.append)

    assert startup.compile_translations(tmp_path) is True
    assert calls == [[Path("lrelease"), tmp_path / "de.ts", "-qm", tmp_path / "de.qm"],
                     [Path("lrelease"), tmp_path / "en.ts", "-qm", tmp_path / "en.qm"]]


def test_qm_only_skips_venv_and_install_and_fails_without_lrelease(tmp_path, monkeypatch):
    monkeypatch.setattr(startup, "ensure_venv", lambda *a: pytest.fail("must not create a venv"))
    monkeypatch.setattr(startup, "install", lambda *a: pytest.fail("must not install"))
    monkeypatch.setattr(startup, "find_lrelease", lambda venv_dir: None)

    assert startup.main(["--qm-only", "--venv", str(tmp_path)]) == 1


def test_full_run_creates_installs_then_compiles(tmp_path, monkeypatch):
    steps = []
    monkeypatch.setattr(startup, "ensure_venv", lambda v: steps.append(("venv", v)))
    monkeypatch.setattr(startup, "install", lambda v, dev: steps.append(("install", dev)))
    monkeypatch.setattr(startup, "compile_translations", lambda v: steps.append(("qm", v)) or True)

    assert startup.main(["--dev", "--venv", str(tmp_path)]) == 0
    assert steps == [("venv", tmp_path.resolve()), ("install", True), ("qm", tmp_path.resolve())]


def test_too_old_python_is_refused(monkeypatch):
    monkeypatch.setattr(startup.sys, "version_info", (3, 11, 9))
    monkeypatch.setattr(startup, "ensure_venv", lambda *a: pytest.fail("must stop before setup"))
    assert startup.main([]) == 1


def test_failed_step_returns_its_exit_code(tmp_path, monkeypatch):
    def fail(*a):
        raise startup.subprocess.CalledProcessError(3, "pip")

    monkeypatch.setattr(startup, "ensure_venv", lambda v: v)
    monkeypatch.setattr(startup, "install", fail)
    assert startup.main(["--venv", str(tmp_path)]) == 3
