# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for MqttPipeline send()/receive() composition (MqttController mocked).

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.atomic.mqtt_pipeline import MqttPipeline


@pytest.fixture
def pipeline():
    with patch('ppc.connectors.atomic.mqtt_pipeline.MqttController') as MockCtrl:
        mock_ctrl = MagicMock()
        # send() reads the topic back from get_settings() (single source of truth is the
        # transport, not a cached copy on the pipeline) — the mock must reflect that.
        mock_ctrl.get_settings.return_value = {"publish_topic": "diyPressoOne/settings"}
        MockCtrl.return_value = mock_ctrl
        yield MqttPipeline(topic="diyPressoOne/#", publish_topic="diyPressoOne/settings",
                            measurement="input"), mock_ctrl


# ── send() ─────────────────────────────────────────────────────────────────────

def test_send_builds_payload_and_publishes_to_topic(pipeline):
    pl, mock_ctrl = pipeline
    pl.send("pump", 1.0)
    mock_ctrl.send.assert_called_once_with("diyPressoOne/settings", "input pump=1.00")


def test_send_uses_topic_updated_after_construction(pipeline):
    # Regression: send() previously cached the constructor's topic in a pipeline-local
    # attribute, never re-read after a later set_settings(publish_topic=...) — publish would
    # silently keep going to the old topic while receive already used the new one.
    pl, mock_ctrl = pipeline
    mock_ctrl.get_settings.return_value = {"publish_topic": "espresso/settings"}
    pl.send("pump", 1.0)
    mock_ctrl.send.assert_called_once_with("espresso/settings", "input pump=1.00")


def test_send_skips_publish_when_publish_topic_empty(pipeline):
    pl, mock_ctrl = pipeline
    mock_ctrl.get_settings.return_value = {"publish_topic": ""}
    pl.send("pump", 1.0)
    mock_ctrl.send.assert_not_called()


def test_send_resets_builder_between_calls(pipeline):
    pl, mock_ctrl = pipeline
    pl.send("pump", 1.0)
    pl.send("valve", 2.0)
    second_payload = mock_ctrl.send.call_args[0][1]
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


def test_on_raw_failed_parse_does_not_raise(pipeline):
    pl, _ = pipeline
    pl.set_output_callback(lambda _: None)
    pl._on_raw("")   # empty string — parse() returns {}; must log and continue silently
