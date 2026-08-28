# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for the Connector ABC's shared helpers.

from ppc.connectors.abc.connector import Connector
from ppc.platform.app_identity import app_settings


def test_settings_int_returns_default_when_key_missing():
    s = app_settings()
    s.remove("test/settings_int")
    assert Connector._settings_int(s, "test/settings_int", 1883) == 1883


## @note Simulates an INI-backed QSettings store, where everything round-trips as str —
## the actual fallback path _settings_int() exists to handle.
def test_settings_int_coerces_bare_str_from_qsettings():
    s = app_settings()
    s.setValue("test/settings_int", "8883")
    assert Connector._settings_int(s, "test/settings_int", 1883) == 8883
    s.remove("test/settings_int")


def test_settings_int_passes_through_real_int():
    s = app_settings()
    s.setValue("test/settings_int", 8883)
    assert Connector._settings_int(s, "test/settings_int", 1883) == 8883
    s.remove("test/settings_int")
