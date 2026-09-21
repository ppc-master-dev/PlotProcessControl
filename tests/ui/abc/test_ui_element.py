# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for the UiElement base class.

import pytest
from ppc.ui.abc.ui_element import UiElement


def test_subclass_missing_on_field_sample_raises_at_definition_time():
    with pytest.raises(TypeError, match="on_field_sample"):
        class Bad(UiElement):
            pass


def test_subclass_implementing_on_field_sample_is_accepted():
    class Good(UiElement):
        def on_field_sample(self, field, timestamp, value):
            pass

    Good()  # no raise


def test_get_menu_defaults_to_none():
    class Minimal(UiElement):
        def on_field_sample(self, field, timestamp, value):
            pass

    assert Minimal().get_menu() is None
