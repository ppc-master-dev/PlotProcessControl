# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtInputTemplate (controller half — see InputView for rendering tests).

import pytest
from ppc.platform.app_identity import app_settings
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.input.input_controller import QtInputTemplate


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
    assert w.get_send_tag() is None


def test_feedback_tag_defaults_to_send_tag(widget):
    assert widget.get_send_tag() == "t_set"
    assert widget.get_field() == "t_set"


def test_feedback_tag_can_differ_from_send_tag(qtbot):
    w = QtInputTemplate(name="Split", tag="t_set", feedback_tag="t_set_ack")
    qtbot.addWidget(w)
    assert w.get_send_tag() == "t_set"
    assert w.get_field() == "t_set_ack"


# ── on_field_sample() ─────────────────────────────────────────────────────────

def test_on_field_sample_updates_value_when_tag_matches(widget):
    widget.on_field_sample("t_set", 0.0, 42.0)
    assert widget._buffer.latest() == 42.0


def test_on_field_sample_ignores_mismatched_tag(widget):
    widget.on_field_sample("other_tag", 0.0, 42.0)
    assert widget._buffer.latest() is None


def test_on_field_sample_follows_feedback_tag_not_send_tag(qtbot):
    w = QtInputTemplate(name="Split", tag="t_set", feedback_tag="t_set_ack")
    qtbot.addWidget(w)
    w.on_field_sample("t_set", 0.0, 1.0)
    assert w._buffer.latest() is None
    w.on_field_sample("t_set_ack", 0.0, 2.0)
    assert w._buffer.latest() == 2.0


# ── setTag() ──────────────────────────────────────────────────────────────────

def test_set_tag_changes_send_tag_only(widget):
    widget.setTag("t_new")
    assert widget.get_send_tag() == "t_new"
    assert widget.get_field() == "t_set"


# ── "Set Send Tag..." / "Set Feedback Tag..." dialogs ───────────────────────────

def test_send_tag_dialog_changes_send_tag_without_rewiring(widget, monkeypatch, qtbot):
    monkeypatch.setattr(
        "ppc.ui.widgets.input.input_controller.QInputDialog.getText",
        lambda *a, **kw: ("t_new", True),
    )
    with qtbot.assertNotEmitted(widget.subscriptionChanged), \
         qtbot.waitSignal(widget.configChanged, timeout=1000):
        widget._open_send_tag_dialog()
    assert widget.get_send_tag() == "t_new"
    assert widget.get_field() == "t_set"


def test_feedback_dialog_offers_filter_fields_plus_current(widget, monkeypatch):
    from unittest.mock import MagicMock
    wiring = MagicMock()
    wiring.get_available_filter_fields.return_value = ["r_lvl", "t_act"]
    widget.set_wiring(wiring)
    offered = {}

    def fake_get_item(parent, title, label, items, current, editable):
        offered.update(items=items, current=current, editable=editable)
        return ("", False)

    monkeypatch.setattr(
        "ppc.ui.widgets.input.input_controller.QInputDialog.getItem", fake_get_item)
    widget._open_feedback_dialog()
    assert offered["items"] == ["r_lvl", "t_act", "t_set"]
    assert offered["items"][offered["current"]] == "t_set"
    assert offered["editable"] is True


def test_feedback_dialog_emits_subscription_and_config_changed(widget, monkeypatch, qtbot):
    monkeypatch.setattr(
        "ppc.ui.widgets.input.input_controller.QInputDialog.getItem",
        lambda *a, **kw: ("t_set_ack", True),
    )
    with qtbot.waitSignal(widget.subscriptionChanged, timeout=1000) as blocker, \
         qtbot.waitSignal(widget.configChanged, timeout=1000):
        widget._open_feedback_dialog()
    assert blocker.args == [["t_set_ack"]]
    assert widget.get_field() == "t_set_ack"
    assert widget.get_send_tag() == "t_set"


def test_feedback_dialog_unchanged_value_emits_nothing(widget, monkeypatch, qtbot):
    monkeypatch.setattr(
        "ppc.ui.widgets.input.input_controller.QInputDialog.getItem",
        lambda *a, **kw: ("t_set", True),
    )
    with qtbot.assertNotEmitted(widget.subscriptionChanged), \
         qtbot.assertNotEmitted(widget.configChanged):
        widget._open_feedback_dialog()


# ── "Set Name..." dialog ─────────────────────────────────────────────────────────

def test_set_name_dialog_updates_name(widget, monkeypatch):
    from ppc.ui.widgets.input import input_controller
    monkeypatch.setattr(input_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    widget._open_name_dialog()
    assert widget._name == "New Name"


def test_set_name_dialog_cancel_keeps_name(widget, monkeypatch):
    from ppc.ui.widgets.input import input_controller
    monkeypatch.setattr(input_controller, "prompt_new_name", lambda *a, **kw: None)
    widget._open_name_dialog()
    assert widget._name == "TestInput"


def test_set_name_updates_view_label(widget):
    widget.setName("New Name")
    assert widget._view._nameLabel.text() == "New Name"


# ── setBoundaries() ───────────────────────────────────────────────────────────────

def test_set_boundaries_updates_view_validator_range(widget):
    widget.setBoundaries(-10.0, 10.0)
    assert widget._view._validator.bottom() == pytest.approx(-10.0)
    assert widget._view._validator.top() == pytest.approx(10.0)


# ── sendValue() ───────────────────────────────────────────────────────────────

def test_send_without_tag_emits_nothing_and_warns(qtbot, caplog):
    w = QtInputTemplate(name="Untagged")
    qtbot.addWidget(w)
    w._view._edit.setText("55")
    with qtbot.assertNotEmitted(w.valueOutput):
        w.sendValue()
    assert "No send tag" in caplog.text


## @note "55,0" not "55.0" — the validator's fixed German locale expects a comma decimal
## separator; sendValue() parses via that same locale (QLocale.toDouble()), no manual
## comma->dot replace.
def test_send_value_emits_when_input_valid_and_changed(widget, qtbot):
    widget._view._edit.setText("55,0")
    with qtbot.waitSignal(widget.valueOutput, timeout=1000) as blocker:
        widget.sendValue()
    assert blocker.args == ["t_set", 55.0]


def test_send_value_does_not_emit_when_unchanged(widget, qtbot):
    widget.setValue(55.0)
    widget._view._edit.setText("55,0")
    with qtbot.assertNotEmitted(widget.valueOutput):
        widget.sendValue()


def test_send_value_does_not_emit_on_invalid_input(widget, qtbot):
    widget._view._edit.setText("not a number")
    with qtbot.assertNotEmitted(widget.valueOutput):
        widget.sendValue()


def test_send_value_clears_field_after_send(widget):
    widget._view._edit.setText("55,0")
    widget.sendValue()
    assert widget._view.text() == ""


def test_send_value_clears_field_when_value_unchanged(widget):
    widget.setValue(55.0)
    widget._view._edit.setText("55,0")
    widget.sendValue()
    assert widget._view.text() == ""


def test_send_value_keeps_invalid_input_for_correction(widget):
    widget._view._edit.setText("500,0")  # above max_val=100
    widget.sendValue()
    assert widget._view.text() == "500,0"


# ── configChanged ──────────────────────────────────────────────────────────────────

def test_set_name_dialog_emits_config_changed(widget, monkeypatch, qtbot):
    from ppc.ui.widgets.input import input_controller
    monkeypatch.setattr(input_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    with qtbot.waitSignal(widget.configChanged, timeout=1000):
        widget._open_name_dialog()


def test_set_range_dialog_emits_config_changed(widget, monkeypatch, qtbot):
    monkeypatch.setattr(
        "ppc.ui.widgets.input.input_controller.QInputDialog.getDouble",
        lambda *a, **kw: (5.0, True),
    )
    with qtbot.waitSignal(widget.configChanged, timeout=1000):
        widget._open_range_dialog()


# ── load_settings() / save_settings() ───────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(widget, qtbot):
    widget._module_key = "input_test"
    widget.setName("Reservoir Setpoint")
    widget._tag = "r_set"
    widget._feedback_tag = "r_lvl_set"
    widget.setBoundaries(0.0, 50.0)
    s = app_settings()
    widget.save_settings(s)

    other = QtInputTemplate(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "input_test"
    other.load_settings(s)

    assert other._name == "Reservoir Setpoint"
    assert other.get_send_tag() == "r_set"
    assert other.get_field() == "r_lvl_set"
    assert (other._min, other._max) == (0.0, 50.0)
    s.remove("input_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(widget):
    s = app_settings()
    s.remove(widget.settings_group)
    widget.load_settings(s)
    assert widget._name == "TestInput"
    assert widget.get_field() == "t_set"
    assert (widget._min, widget._max) == (0.0, 100.0)


# ── contract shape ────────────────────────────────────────────────────────────
## @note Generic on_field_sample() dispatch lets Wiring.resolve() connect to this name
## instead of hardcoding .replot(), closing a crash risk flagged early in the project's own
## code-smells review. The contract is now the UiElement base class (ppc/ui/abc/ui_element.py),
## not a structural Protocol standing in for one.

def test_input_template_satisfies_ui_element(widget):
    assert isinstance(widget, UiElement)
