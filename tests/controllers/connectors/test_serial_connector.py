# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for SerialConnector._on_message path.

import pytest
from unittest.mock import patch
from ppc.controllers.connectors.serial_connector import SerialConnector


@pytest.fixture
def connector(qtbot):
    return SerialConnector()


# ── _on_message happy path ─────────────────────────────────────────────────────

def test_on_message_valid_emits_raw_data(qtbot, connector):
    with qtbot.waitSignal(connector._raw_data, timeout=1000) as sig:
        connector._on_message("espresso temp=91.5 1000000000000000000")
    assert sig.args[0]["temp"] == pytest.approx(91.5)


# ── _on_message error path ─────────────────────────────────────────────────────

def test_on_message_parse_error_no_emit(qtbot, connector):
    emitted = []
    connector._raw_data.connect(emitted.append)
    with patch.object(connector._parser, 'parse', return_value={}):
        connector._on_message("anything")
    assert emitted == []
