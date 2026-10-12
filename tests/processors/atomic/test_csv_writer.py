# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for CsvWriter (atomic).

import csv
import pytest
from ppc.processors.atomic import csv_writer
from ppc.processors.atomic.csv_writer import CsvWriter

DATA = {"time": 1000.0, "t_act": 91.5}


@pytest.fixture
def writer():
    return CsvWriter()


def test_creates_file_with_header(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, DATA)
    lines = filepath.read_text().splitlines()
    assert lines[0] == "time,t_act"
    assert len(lines) == 2


def test_appends_without_second_header(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, DATA)
    writer.write(filepath, DATA)
    lines = filepath.read_text().splitlines()
    assert lines[0] == "time,t_act"
    assert len(lines) == 3


def test_values_match_input(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, DATA)
    with open(filepath) as f:
        rows = list(csv.DictReader(f))
    assert float(rows[0]["time"]) == pytest.approx(1000.0)
    assert float(rows[0]["t_act"]) == pytest.approx(91.5)


def test_multiple_rows_all_present(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1000.0, "t_act": 91.5})
    writer.write(filepath, {"time": 2000.0, "t_act": 92.0})
    with open(filepath) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    assert float(rows[1]["t_act"]) == pytest.approx(92.0)


# ── grow-only header ─────────────────────────────────────────────────────────────

def _rows(filepath) -> list[list[str]]:
    with open(filepath, newline="") as f:
        return list(csv.reader(f))


def test_new_key_is_appended_as_last_column_and_header_rewritten(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0, "t_act": 91.5})
    writer.write(filepath, {"time": 2.0, "t_act": 92.0, "boil_err": "OUT_OF_RANGE"})
    assert _rows(filepath) == [
        ["time", "t_act", "boil_err"],
        ["1.0", "91.5"],
        ["2.0", "92.0", "OUT_OF_RANGE"],
    ]


## @note The DiyPresso case: an error field that is only sent while active must not shift the
## columns after it once it disappears again.
def test_missing_key_leaves_its_cell_empty(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0, "boil_err": "OUT_OF_RANGE", "t_act": 91.5})
    writer.write(filepath, {"time": 2.0, "t_act": 92.0})
    assert _rows(filepath) == [
        ["time", "boil_err", "t_act"],
        ["1.0", "OUT_OF_RANGE", "91.5"],
        ["2.0", "", "92.0"],
    ]


def test_column_order_ignores_key_order_of_later_rows(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0, "t_act": 91.5})
    writer.write(filepath, {"t_act": 92.0, "time": 2.0})
    assert _rows(filepath)[2] == ["2.0", "92.0"]


def test_header_rewrite_keeps_every_earlier_row_and_leaves_no_temp_file(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    for i in range(100):
        writer.write(filepath, {"time": float(i)})
    writer.write(filepath, {"time": 100.0, "t_act": 1.0})
    rows = _rows(filepath)
    assert len(rows) == 102
    assert [r[0] for r in rows[1:]] == [str(float(i)) for i in range(101)]
    assert [p.name for p in tmp_path.iterdir()] == ["test.csv"]


def test_continues_an_existing_file_under_its_own_header(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0, "t_act": 91.5})

    CsvWriter().write(filepath, {"t_act": 92.0, "time": 2.0})

    assert _rows(filepath) == [["time", "t_act"], ["1.0", "91.5"], ["2.0", "92.0"]]


def test_switching_files_starts_a_fresh_column_set(tmp_path, writer):
    writer.write(tmp_path / "a.csv", {"time": 1.0, "t_act": 91.5})
    writer.write(tmp_path / "b.csv", {"time": 2.0, "r_lvl": 40.0})
    assert _rows(tmp_path / "b.csv") == [["time", "r_lvl"], ["2.0", "40.0"]]


## @brief Make the header swap fail the way it does while Excel holds the file open on Windows.
def _lock_replace(monkeypatch):
    def locked(src, dst):
        raise PermissionError(13, "file is being used by another process", str(dst))
    monkeypatch.setattr(csv_writer.os, "replace", locked)


def test_failed_header_rewrite_keeps_the_column_set_in_step_with_the_file(tmp_path, writer, monkeypatch):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0})
    with monkeypatch.context() as m:
        _lock_replace(m)
        with pytest.raises(PermissionError):
            writer.write(filepath, {"time": 2.0, "t_act": 91.5})

    writer.write(filepath, {"time": 3.0, "t_act": 92.0})

    assert _rows(filepath) == [["time", "t_act"], ["1.0"], ["3.0", "92.0"]]


def test_failed_header_rewrite_removes_its_temp_file(tmp_path, writer, monkeypatch):
    filepath = tmp_path / "test.csv"
    writer.write(filepath, {"time": 1.0})
    _lock_replace(monkeypatch)
    with pytest.raises(PermissionError):
        writer.write(filepath, {"time": 2.0, "t_act": 91.5})
    assert [p.name for p in tmp_path.iterdir()] == ["test.csv"]


## @brief A value csv cannot turn into text — makes writerow() fail after the header is written.
class _Unprintable:
    def __str__(self):
        raise ValueError("unprintable")


def test_failed_first_row_does_not_write_the_header_twice(tmp_path, writer):
    filepath = tmp_path / "test.csv"
    with pytest.raises(ValueError):
        writer.write(filepath, {"time": 1.0, "msg": _Unprintable()})

    writer.write(filepath, {"time": 2.0, "msg": "ok"})

    assert _rows(filepath) == [["time", "msg"], ["2.0", "ok"]]
