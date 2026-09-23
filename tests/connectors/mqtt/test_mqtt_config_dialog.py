# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for MqttConfigDialog's topic scan flow (TopicScanner and modal
## follow-up dialogs mocked — nothing here may block on exec()).

import pytest
from unittest.mock import MagicMock, patch
from ppc.connectors.mqtt.mqtt_config_dialog import MqttConfigDialog

DIALOG = 'ppc.connectors.mqtt.mqtt_config_dialog'


@pytest.fixture
def dialog(qtbot):
    scanner = MagicMock()
    scanner.connected.return_value = True
    scanner.stop.return_value = []
    d = MqttConfigDialog(broker="broker.local", port=1884, topic="old/#",
                         publish_topic="diyPressoOne/settings", keep_alive=60, scanner=scanner)
    qtbot.addWidget(d)
    return d, scanner


def test_scan_uses_the_broker_currently_entered(dialog):
    d, scanner = dialog
    d._broker.setText("other.local")
    d._start_scan()
    scanner.start.assert_called_once_with("other.local", 1884)
    assert not d._scan_button.isEnabled()
    assert d._scan_timer.isActive()


def test_picked_candidate_lands_in_subscribe_field_only(dialog):
    d, scanner = dialog
    scanner.stop.return_value = ["diyPressoOne/state/A1B2"]
    d._start_scan()
    with patch(f'{DIALOG}.QInputDialog.getItem', return_value=("diyPressoOne/state/#", True)) as get_item:
        d._finish_scan()
    offered = get_item.call_args.args[3]
    assert "diyPressoOne/state/#" in offered
    settings = d.get_settings()
    assert settings["topic"] == "diyPressoOne/state/#"
    assert settings["publish_topic"] == "diyPressoOne/settings"
    assert d._scan_button.isEnabled()


def test_cancelled_pick_keeps_existing_topic(dialog):
    d, scanner = dialog
    scanner.stop.return_value = ["a/b"]
    with patch(f'{DIALOG}.QInputDialog.getItem', return_value=("a/#", False)):
        d._finish_scan()
    assert d.get_settings()["topic"] == "old/#"


def test_unreachable_broker_warns_instead_of_offering_empty_list(dialog):
    d, scanner = dialog
    scanner.connected.return_value = False
    with patch(f'{DIALOG}.QMessageBox.warning') as warn, \
         patch(f'{DIALOG}.QInputDialog.getItem') as get_item:
        d._finish_scan()
    warn.assert_called_once()
    get_item.assert_not_called()


def test_silent_broker_informs_instead_of_offering_empty_list(dialog):
    d, _ = dialog
    with patch(f'{DIALOG}.QMessageBox.information') as info, \
         patch(f'{DIALOG}.QInputDialog.getItem') as get_item:
        d._finish_scan()
    info.assert_called_once()
    get_item.assert_not_called()


def test_closing_dialog_mid_scan_stops_scanner(dialog):
    d, scanner = dialog
    d._start_scan()
    d.reject()
    scanner.stop.assert_called_once()
    assert not d._scan_timer.isActive()
