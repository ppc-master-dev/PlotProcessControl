# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for SerialPipeline send()/receive() composition (SerialController mocked).

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.atomic.serial_pipeline import SerialPipeline


@pytest.fixture
def pipeline():
    with patch('ppc.connectors.atomic.serial_pipeline.SerialController') as MockCtrl:
        mock_ctrl = MagicMock()
        MockCtrl.return_value = mock_ctrl
        yield SerialPipeline("input"), mock_ctrl


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_builds_payload_and_writes_to_port(pipeline):
    pl, mock_ctrl = pipeline
    pl.send("pump", 1.0)
    mock_ctrl.send.assert_called_once_with("input pump=1.00")


def test_send_resets_builder_between_calls(pipeline):
    pl, mock_ctrl = pipeline
    pl.send("pump", 1.0)
    pl.send("valve", 2.0)
    second_payload = mock_ctrl.send.call_args[0][0]
    assert "pump" not in second_payload
    assert "valve=2.00" in second_payload


# ── receive path ────────────────────────────────────────────────────────────────

def test_on_raw_valid_payload_invokes_output_callback(pipeline):
    pl, _ = pipeline
    received = []
    pl.set_output_callback(received.append)
    pl._on_raw("espresso temp=91.5 1000000000000000000")
    assert received[0]["temp"] == pytest.approx(91.5)


def test_on_raw_invalid_payload_no_callback(pipeline):
    pl, _ = pipeline
    received = []
    pl.set_output_callback(received.append)
    pl._on_raw("malformed")
    assert received == []
