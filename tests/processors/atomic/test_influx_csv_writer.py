# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for InfluxCsvWriter (session management + timestamp enrichment).

import builtins
import csv
import datetime
import logging
import os
from pathlib import Path
import pytest
from ppc.processors.atomic import csv_writer
from ppc.processors.atomic.influx_csv_writer import InfluxCsvWriter

DATA = {"time": 12345.0, "t_act": 91.5}


@pytest.fixture
def writer(tmp_path):
    return InfluxCsvWriter(data_history=tmp_path)


## @brief Without an explicit path the writer uses DEFAULT_DATA_HISTORY as it is at construction
## time — what lets the session fixture keep tests out of the real ~/ppc/DataHistory.
def test_default_root_is_read_at_construction(tmp_path, monkeypatch):
    from ppc.processors.atomic import influx_csv_writer
    monkeypatch.setattr(influx_csv_writer, "DEFAULT_DATA_HISTORY", tmp_path / "redirected")
    assert InfluxCsvWriter().data_history == tmp_path / "redirected"
    assert (tmp_path / "redirected").is_dir()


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


## @note The parser delivers 'time' after the fields — the CSV still leads with it.
def test_time_is_first_column_then_time_str(writer, tmp_path):
    writer.process({"t_act": 91.5, "time": 12345.0})
    header = next(tmp_path.rglob("*.csv")).read_text().splitlines()[0]
    assert header == "time,time_str,t_act"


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


def test_new_session_never_appends_to_an_earlier_sessions_file(tmp_path):
    InfluxCsvWriter(data_history=tmp_path).process({"time": 1.0, "u_rig": 5.0})
    InfluxCsvWriter(data_history=tmp_path).process({"time": 2.0, "t_act": 91.5})

    files = sorted(tmp_path.rglob("*.csv"))
    assert len(files) == 2  # also when both started within the same second
    headers = {f.read_text().splitlines()[0] for f in files}
    assert headers == {"time,time_str,u_rig", "time,time_str,t_act"}


def test_day_rollover_starts_a_new_file_in_the_next_days_folder(writer, tmp_path):
    first = writer._get_filepath(datetime.datetime(2026, 10, 2, 23, 59, 59))
    first.touch()
    second = writer._get_filepath(datetime.datetime(2026, 10, 3, 0, 0, 1))

    assert first.parent.name == "2026-10-02"
    assert second == tmp_path / "2026-10-03" / "00h00m01s.csv"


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


# ── locked session file (Excel on Windows) ───────────────────────────────────────

## @brief Lock paths the way Excel does on Windows: reading still works, appending to or
## replacing the file raises PermissionError. Returns the mutable set of locked paths.
@pytest.fixture
def locked(monkeypatch) -> set[Path]:
    paths: set[Path] = set()
    real_open, real_replace = builtins.open, os.replace

    def open_(file, mode="r", *args, **kwargs):
        if Path(file) in paths and mode != "r":
            raise PermissionError(13, "file is being used by another process", str(file))
        return real_open(file, mode, *args, **kwargs)

    def replace(src, dst):
        if Path(dst) in paths:
            raise PermissionError(13, "file is being used by another process", str(dst))
        real_replace(src, dst)

    monkeypatch.setattr(csv_writer, "open", open_, raising=False)
    monkeypatch.setattr(csv_writer.os, "replace", replace)
    return paths


def _session_file(tmp_path) -> Path:
    return next(tmp_path.rglob("*.csv"))


def test_locked_session_file_continues_in_a_part_file(writer, tmp_path, locked):
    writer.process({"time": 1.0, "t_act": 91.5})
    first = _session_file(tmp_path)
    locked.add(first)

    writer.process({"time": 2.0, "t_act": 92.0})
    writer.process({"time": 3.0, "t_act": 92.5})

    part2 = first.with_name(f"{first.stem}_part2.csv")
    assert [r["time"] for r in csv.DictReader(first.open())] == ["1.0"]
    assert [r["time"] for r in csv.DictReader(part2.open())] == ["2.0", "3.0"]


def test_new_field_while_locked_lands_in_the_part_file_with_its_header(writer, tmp_path, locked):
    writer.process({"time": 1.0, "t_act": 91.5})
    first = _session_file(tmp_path)
    locked.add(first)

    writer.process({"time": 2.0, "t_act": 92.0, "err": "OUT_OF_RANGE"})

    part2 = first.with_name(f"{first.stem}_part2.csv")
    assert first.read_text().splitlines()[0] == "time,time_str,t_act"
    assert part2.read_text().splitlines()[0] == "time,time_str,t_act,err"
    assert sorted(p.name for p in first.parent.iterdir()) == [first.name, part2.name]


def test_locked_part_file_moves_on_to_the_next_part(writer, tmp_path, locked):
    writer.process(DATA.copy())
    first = _session_file(tmp_path)
    locked.add(first)
    writer.process(DATA.copy())
    locked.add(first.with_name(f"{first.stem}_part2.csv"))

    writer.process(DATA.copy())

    assert first.with_name(f"{first.stem}_part3.csv").exists()


def test_record_is_dropped_if_the_new_part_fails_too(writer, tmp_path, locked):
    writer.process(DATA.copy())
    first = _session_file(tmp_path)
    locked.update({first, first.with_name(f"{first.stem}_part2.csv")})

    with pytest.raises(PermissionError):
        writer.process(DATA.copy())


def test_other_os_errors_do_not_start_a_part_file(writer, tmp_path, monkeypatch):
    writer.process(DATA.copy())

    def disk_full(*args, **kwargs):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(csv_writer, "open", disk_full, raising=False)

    with pytest.raises(OSError):
        writer.process(DATA.copy())
    assert len(list(tmp_path.rglob("*.csv"))) == 1


def test_switching_to_a_part_file_logs_one_warning(writer, tmp_path, locked, caplog):
    writer.process(DATA.copy())
    first = _session_file(tmp_path)
    locked.add(first)

    with caplog.at_level(logging.WARNING, logger="ppc.influx_csv_writer"):
        writer.process(DATA.copy())
        writer.process(DATA.copy())

    assert len(caplog.records) == 1
    assert f"{first.stem}_part2.csv" in caplog.records[0].getMessage()


def test_day_rollover_restarts_part_numbering(writer, tmp_path, locked):
    writer.process(DATA.copy())
    first = _session_file(tmp_path)
    locked.add(first)
    writer.process(DATA.copy())

    next_day = writer._get_filepath(datetime.datetime.now() + datetime.timedelta(days=1))

    assert writer._next_part_path(next_day.parent).name == f"{next_day.stem}_part2.csv"
