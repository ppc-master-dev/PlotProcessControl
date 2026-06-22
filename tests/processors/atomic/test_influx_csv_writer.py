# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for InfluxCsvWriter (session management + timestamp enrichment).

import csv
import datetime
import pytest
from ppc.processors.atomic.influx_csv_writer import InfluxCsvWriter

DATA = {"time": 12345.0, "t_act": 91.5}


@pytest.fixture
def writer(tmp_path):
    return InfluxCsvWriter(data_history=tmp_path)


def _read_rows(tmp_path) -> list[dict]:
    files = list(tmp_path.rglob("*.csv"))
    assert len(files) == 1
    with open(files[0]) as f:
        return list(csv.DictReader(f))


def test_time_str_added(writer, tmp_path):
    writer.process(DATA.copy())
    assert "time_str" in _read_rows(tmp_path)[0]


def test_time_str_format(writer, tmp_path):
    writer.process(DATA.copy())
    time_str = _read_rows(tmp_path)[0]["time_str"]
    datetime.datetime.strptime(time_str, "%Y-%m-%dT%H:%M:%S")


def test_raw_time_preserved(writer, tmp_path):
    writer.process(DATA.copy())
    assert float(_read_rows(tmp_path)[0]["time"]) == pytest.approx(12345.0)


def test_caller_dict_not_mutated(writer):
    data = {"time": 12345.0, "t_act": 91.5}
    writer.process(data)
    assert set(data.keys()) == {"time", "t_act"}
    assert data["time"] == 12345.0


def test_session_file_created(writer, tmp_path):
    writer.process(DATA.copy())
    assert len(list(tmp_path.rglob("*.csv"))) == 1


def test_second_call_appends_to_same_file(writer, tmp_path):
    writer.process(DATA.copy())
    writer.process(DATA.copy())
    assert len(list(tmp_path.rglob("*.csv"))) == 1
    assert len(_read_rows(tmp_path)) == 2


def test_default_fields_is_none(writer):
    assert writer.get_fields() is None


def test_field_selection_narrows_columns(tmp_path):
    writer = InfluxCsvWriter(data_history=tmp_path, fields=["t_act"])
    writer.process(DATA.copy())
    row = _read_rows(tmp_path)[0]
    assert "t_act" in row
    assert "time" not in row


def test_field_selection_keeps_time_str(tmp_path):
    writer = InfluxCsvWriter(data_history=tmp_path, fields=["t_act"])
    writer.process(DATA.copy())
    assert "time_str" in _read_rows(tmp_path)[0]


def test_set_fields_overrides_constructor_value(writer):
    writer.set_fields(["t_act"])
    assert writer.get_fields() == ["t_act"]
    writer.set_fields(None)
    assert writer.get_fields() is None


def test_default_labels_is_empty(writer):
    assert writer.get_labels() == {}


def test_label_renames_csv_header(tmp_path):
    writer = InfluxCsvWriter(data_history=tmp_path, labels={"t_act": "Actual Temp"})
    writer.process(DATA.copy())
    row = _read_rows(tmp_path)[0]
    assert "Actual Temp" in row
    assert "t_act" not in row


def test_label_without_field_selection_keeps_other_keys(tmp_path):
    writer = InfluxCsvWriter(data_history=tmp_path, labels={"t_act": "Actual Temp"})
    writer.process(DATA.copy())
    row = _read_rows(tmp_path)[0]
    assert "time" in row


def test_field_selection_and_label_combined(tmp_path):
    writer = InfluxCsvWriter(data_history=tmp_path, fields=["t_act"], labels={"t_act": "Actual Temp"})
    writer.process(DATA.copy())
    row = _read_rows(tmp_path)[0]
    assert "Actual Temp" in row
    assert "time" not in row
    assert "t_act" not in row


def test_set_labels_overrides_constructor_value(writer):
    writer.set_labels({"t_act": "Actual Temp"})
    assert writer.get_labels() == {"t_act": "Actual Temp"}
    writer.set_labels(None)
    assert writer.get_labels() == {}
