# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Guards the shipped config.py against device-specific presets.

from ppc.config import CONNECTOR_CONFIG, PROCESSOR_CONFIG, UI_CONFIG


## @note A fresh install starts unconfigured on purpose — every topic, field and tag comes from
## the user via the menus. Tests that need a configured device use the device_config fixture.
def test_no_topic_or_send_tag_preset():
    for cfg in CONNECTOR_CONFIG.values():
        assert not cfg.get("topic")
        assert not cfg.get("publish_topic")
        assert "send_tags" not in cfg


def test_no_filter_field_preset():
    for cfg in PROCESSOR_CONFIG.values():
        assert not cfg.get("field")


def test_no_ui_tag_or_subscription_preset():
    for cfg in UI_CONFIG.values():
        assert not cfg.get("tag")
        assert not cfg.get("subscribe")
