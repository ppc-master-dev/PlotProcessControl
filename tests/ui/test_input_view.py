# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for InputView (pure rendering — see test_input_controller.py for buffering/menu/signals).

import pytest
from ppc.ui.widgets.input.input_view import InputView


@pytest.fixture
def view(qtbot):
    v = InputView(name="TestView")
    qtbot.addWidget(v)
    return v


# ── construction ────────────────────────────────────────────────────────────────

def test_name_label_set_at_construction(view):
    assert view._name_label.text() == "TestView"


def test_setpoint_shows_no_value_at_construction(view):
    assert view._setpoint_label.text() == "Setpoint: No Value"


# ── set_name() ──────────────────────────────────────────────────────────────────

def test_set_name_updates_label(view):
    view.set_name("Renamed")
    assert view._name_label.text() == "Renamed"


# ── show_setpoint() ───────────────────────────────────────────────────────────────

def test_show_setpoint_formats_value(view):
    view.show_setpoint(42.5)
    assert view._setpoint_label.text() == "Setpoint: 42.50"


def test_show_setpoint_none_shows_no_value(view):
    view.show_setpoint(42.5)
    view.show_setpoint(None)
    assert view._setpoint_label.text() == "Setpoint: No Value"


# ── set_range() / has_acceptable_input() ──────────────────────────────────────────

def test_set_range_rejects_value_outside_new_bounds(view):
    view.set_range(0.0, 10.0)
    view._edit.setText("55.0")
    assert view.has_acceptable_input() is False


def test_set_range_accepts_value_inside_new_bounds(view):
    view.set_range(0.0, 100.0)
    view._edit.setText("55.0")
    assert view.has_acceptable_input() is True


# ── text() / parse_current_text() ─────────────────────────────────────────────────

def test_text_returns_raw_edit_text(view):
    view._edit.setText("55.0")
    assert view.text() == "55.0"


def test_parse_current_text_uses_dot_decimal(view):
    view._edit.setText("55.5")
    value, ok = view.parse_current_text()
    assert ok is True
    assert value == pytest.approx(55.5)


def test_typed_comma_becomes_dot_decimal(view, qtbot):
    qtbot.keyClicks(view._edit, "55,5")
    assert view.text() == "55.5"
    value, ok = view.parse_current_text()
    assert ok is True
    assert value == pytest.approx(55.5)


## @note A grouping locale reads "6.100" as 6100 — the dot must be a decimal point here.
def test_dot_is_never_read_as_digit_grouping(view, qtbot):
    qtbot.keyClicks(view._edit, "6.100")
    value, ok = view.parse_current_text()
    assert ok is True
    assert value == pytest.approx(6.1)


# ── retranslation ──────────────────────────────────────────────────────────────────

def test_retranslate_preserves_currently_shown_value(view):
    view.show_setpoint(42.5)
    view._retranslate()
    assert view._setpoint_label.text() == "Setpoint: 42.50"


def test_retranslate_preserves_no_value_state(view):
    view._retranslate()
    assert view._setpoint_label.text() == "Setpoint: No Value"
