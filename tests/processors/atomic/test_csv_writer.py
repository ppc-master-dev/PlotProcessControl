# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for CsvWriter (atomic).

import csv
import pytest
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
