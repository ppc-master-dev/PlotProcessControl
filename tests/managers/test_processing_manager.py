# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ProcessingManager.

import logging
import pytest
from unittest.mock import MagicMock, patch
from ppc.managers.processing_manager import ProcessingManager
from ppc.contracts import FieldSample


@pytest.fixture
def manager(qtbot):
    mock_filter = MagicMock()
    mock_filter.output_type = FieldSample
    mock_filter.get_field.return_value = "t_act"
    mock_writer = MagicMock()
    mock_writer.output_type = None
    with patch('ppc.managers.processing_manager.ModuleLoader.instantiate',
               return_value=[mock_filter, mock_writer]):
        mgr = ProcessingManager()
        yield mgr, mock_filter, mock_writer


# ── process() ──────────────────────────────────────────────────────────────────

def test_process_fans_out_to_every_processor(manager):
    mgr, mock_filter, mock_writer = manager
    payload = {"t_act": 90.0, "time": 1000.0}
    mgr.process(payload)
    mock_filter.process.assert_called_once_with(payload)
    mock_writer.process.assert_called_once_with(payload)


def test_process_drops_payload_missing_time_key(manager, caplog):
    # T097 point 3: a record missing 'time' must never reach any processor.
    mgr, mock_filter, mock_writer = manager
    with caplog.at_level(logging.WARNING, logger='ppc.processing_manager'):
        mgr.process({"t_act": 90.0, "t_set": 95.0})
    mock_filter.process.assert_not_called()
    mock_writer.process.assert_not_called()
    assert "missing minimum required keys" in caplog.text


# ── get_field_producers() ─────────────────────────────────────────────────────

def test_get_field_producers_returns_only_field_sample_output(manager):
    mgr, mock_filter, mock_writer = manager
    producers = mgr.get_field_producers()
    assert mock_filter in producers
    assert mock_writer not in producers


# ── get_producers_by_field() ──────────────────────────────────────────────────

def test_get_producers_by_field_keyed_by_declared_field(manager):
    mgr, mock_filter, _ = manager
    producers = mgr.get_producers_by_field()
    assert producers["t_act"] is mock_filter


def test_get_producers_by_field_warns_on_duplicate_field(manager, caplog):
    # T097 point 1: two active processors declaring the same field must log a
    # warning naming both, not silently let the second overwrite the first.
    mgr, mock_filter, _ = manager
    dup_filter = MagicMock()
    dup_filter.output_type = FieldSample
    dup_filter.get_field.return_value = "t_act"
    mgr._processors.append(dup_filter)

    with caplog.at_level(logging.WARNING, logger='ppc.processing_manager'):
        producers = mgr.get_producers_by_field()

    assert producers["t_act"] is dup_filter
    assert "duplicate field producer" in caplog.text


# ── collect_menus() ────────────────────────────────────────────────────────────

def test_collect_menus_empty_when_no_processor_has_menu(manager):
    mgr, mock_filter, mock_writer = manager
    del mock_filter.get_menu   # hasattr() must return False, not a MagicMock stub
    del mock_writer.get_menu
    assert mgr.collect_menus() == []


def test_collect_menus_wraps_contributed_menus_under_processing(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_filter, mock_writer = manager
    mock_filter.get_menu.return_value = QMenu("Filter")
    del mock_writer.get_menu
    menus = mgr.collect_menus()
    assert len(menus) == 1
    assert menus[0].title() == "Processing"
