# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtInputTemplate.

import pytest
from ppc.ui.widgets.input import QtInputTemplate


@pytest.fixture
def widget(qtbot):
    w = QtInputTemplate(name="TestInput", tag="t_set", min_val=0.0, max_val=100.0)
    qtbot.addWidget(w)
    return w


# ── construction ────────────────────────────────────────────────────────────────

def test_tag_set_at_construction(widget):
    assert widget.get_field() == "t_set"


def test_tag_none_by_default(qtbot):
    w = QtInputTemplate(name="Unconfigured")
    qtbot.addWidget(w)
    assert w.get_field() is None


# ── onFieldReceived() ─────────────────────────────────────────────────────────

def test_on_field_received_updates_value_when_tag_matches(widget):
    widget.onFieldReceived("t_set", 42.0)
    assert widget._now_value == 42.0


def test_on_field_received_ignores_mismatched_tag(widget):
    widget.onFieldReceived("other_tag", 42.0)
    assert widget._now_value is None


# ── setTag() ──────────────────────────────────────────────────────────────────

def test_set_tag_changes_field(widget):
    widget.setTag("t_new")
    assert widget.get_field() == "t_new"


# ── sendValue() ───────────────────────────────────────────────────────────────

## @note "55,0" not "55.0" — QDoubleValidator follows the system locale (German comma
## decimal separator here); sendValue() converts back to a dot before float() itself.
def test_send_value_emits_when_input_valid_and_changed(widget, qtbot):
    widget._edit.setText("55,0")
    with qtbot.waitSignal(widget.valueOutput, timeout=1000) as blocker:
        widget.sendValue()
    assert blocker.args == ["t_set", 55.0]


def test_send_value_does_not_emit_when_unchanged(widget, qtbot):
    widget.setValue(55.0)
    widget._edit.setText("55,0")
    with qtbot.assertNotEmitted(widget.valueOutput):
        widget.sendValue()


def test_send_value_does_not_emit_on_invalid_input(widget, qtbot):
    widget._edit.setText("not a number")
    with qtbot.assertNotEmitted(widget.valueOutput):
        widget.sendValue()


# ── contract shape ────────────────────────────────────────────────────────────
## @note Regression guard, not a behavior test: QtInputTemplate must not gain a .replot()
## method under the same name as QtPlotTemplate's — see ppc_code_smells.txt point 13/T104
## for the Wiring.resolve() risk this distinction protects against.

def test_input_template_has_no_replot_method(widget):
    assert not hasattr(widget, "replot")
