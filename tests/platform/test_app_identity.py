# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for app_identity — settings_list() QSettings normalization.

from ppc.platform.app_identity import app_settings, settings_list


def test_settings_list_returns_default_when_key_missing():
    s = app_settings()
    s.remove("test/settings_list")
    assert settings_list(s, "test/settings_list", ["a", "b"]) == ["a", "b"]


## @note Simulates the QSettings quirk settings_list() exists for: a single-entry list
## saved earlier can come back as a bare str on some backends, not a one-element list.
def test_settings_list_wraps_bare_str_from_qsettings():
    s = app_settings()
    s.setValue("test/settings_list", "solo")
    assert settings_list(s, "test/settings_list", []) == ["solo"]
    s.remove("test/settings_list")


def test_settings_list_passes_through_real_list():
    s = app_settings()
    s.setValue("test/settings_list", ["a", "b", "c"])
    assert settings_list(s, "test/settings_list", []) == ["a", "b", "c"]
    s.remove("test/settings_list")
