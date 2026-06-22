# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtCsvWriter (Qt wrapper).

import pytest
from unittest.mock import MagicMock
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
