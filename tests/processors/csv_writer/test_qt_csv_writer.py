# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtCsvWriter (Qt wrapper).

import pytest
from unittest.mock import MagicMock
from ppc.platform.app_identity import app_settings
from ppc.processors.csv_writer.qt_csv_writer import QtCsvWriter
from ppc.processors.abc.processor import Processor

DATA = {"time": 12345.0, "t_act": 91.5}


@pytest.fixture
def writer(qtbot):
    return QtCsvWriter()


def test_get_menu_returns_menu(writer):
    from PySide6.QtWidgets import QMenu
    assert isinstance(writer.get_menu(), QMenu)


def test_is_processor(writer):
    assert isinstance(writer, Processor)


def test_process_delegates(writer):
    mock_inner = MagicMock()
    writer._writer = mock_inner
    writer.process(DATA)
    mock_inner.process.assert_called_once_with(DATA)


def test_exception_not_propagated(writer):
    writer._writer.process = MagicMock(side_effect=OSError("disk full"))
    writer.process(DATA)  # must not raise


def test_fields_kwarg_forwarded(qtbot):
    writer = QtCsvWriter(fields=["t_act"])
    assert writer._writer.get_fields() == ["t_act"]


def test_menu_has_configure_fields_action(writer):
    menu = writer.get_menu()
    titles = [a.text() for a in menu.actions()]
    assert "Configure Fields..." in titles


def test_fields_dialog_updates_writer(writer, monkeypatch):
    from ppc.processors.csv_writer import qt_csv_writer
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText", lambda *a, **kw: ("t_act, t_set", True)
    )
    writer._open_fields_dialog()
    assert writer._writer.get_fields() == ["t_act", "t_set"]


def test_fields_dialog_parses_label_overrides(writer, monkeypatch):
    from ppc.processors.csv_writer import qt_csv_writer
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText",
        lambda *a, **kw: ("t_act=Actual Temp, t_set", True)
    )
    writer._open_fields_dialog()
    assert writer._writer.get_fields() == ["t_act", "t_set"]
    assert writer._writer.get_labels() == {"t_act": "Actual Temp"}


def test_fields_dialog_empty_text_means_all(writer, monkeypatch):
    from ppc.processors.csv_writer import qt_csv_writer
    writer._writer.set_fields(["t_act"])
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText", lambda *a, **kw: ("", True)
    )
    writer._open_fields_dialog()
    assert writer._writer.get_fields() is None
    assert writer._writer.get_labels() == {}


def test_fields_dialog_cancel_keeps_selection(writer, monkeypatch):
    from ppc.processors.csv_writer import qt_csv_writer
    writer._writer.set_fields(["t_act"])
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText", lambda *a, **kw: ("", False)
    )
    writer._open_fields_dialog()
    assert writer._writer.get_fields() == ["t_act"]


# ── configChanged ──────────────────────────────────────────────────────────────────

def test_fields_dialog_emits_config_changed(writer, monkeypatch, qtbot):
    from ppc.processors.csv_writer import qt_csv_writer
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText", lambda *a, **kw: ("t_act", True)
    )
    with qtbot.waitSignal(writer.configChanged, timeout=1000):
        writer._open_fields_dialog()


def test_fields_dialog_cancel_does_not_emit_config_changed(writer, monkeypatch, qtbot):
    from ppc.processors.csv_writer import qt_csv_writer
    monkeypatch.setattr(
        qt_csv_writer.QInputDialog, "getText", lambda *a, **kw: ("t_act", False)
    )
    with qtbot.assertNotEmitted(writer.configChanged):
        writer._open_fields_dialog()


# ── load_settings() / save_settings() ───────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(writer, qtbot):
    writer._module_key = "csv_writer_test"
    writer._writer.set_fields(["t_act", "t_set"])
    writer._writer.set_labels({"t_act": "Actual Temp"})
    s = app_settings()
    writer.save_settings(s)

    other = QtCsvWriter()
    other._module_key = "csv_writer_test"
    other.load_settings(s)

    assert other._writer.get_fields() == ["t_act", "t_set"]
    assert other._writer.get_labels() == {"t_act": "Actual Temp"}
    s.remove("csv_writer_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(writer):
    s = app_settings()
    s.remove(writer.settings_group)
    writer.load_settings(s)
    assert writer._writer.get_fields() is None
    assert writer._writer.get_labels() == {}
