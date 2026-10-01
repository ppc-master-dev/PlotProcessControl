# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for AxisRangeDialog.

from ppc.ui.widgets.plot.axis_range_dialog import AxisRange, AxisRangeDialog


def _make(qtbot, ranges):
    d = AxisRangeDialog(ranges)
    qtbot.addWidget(d)
    return d


def test_get_ranges_returns_initial_values_unchanged(qtbot):
    ranges = {"t_act": AxisRange(), "r_lvl": AxisRange(False, 10.0, 60.0)}
    assert _make(qtbot, ranges).get_ranges() == ranges


def test_spin_boxes_disabled_while_auto(qtbot):
    d = _make(qtbot, {"t_act": AxisRange(True, 0.0, 100.0)})
    auto, y_min, y_max = d._rows["t_act"]
    assert not y_min.isEnabled() and not y_max.isEnabled()
    auto.setChecked(False)
    assert y_min.isEnabled() and y_max.isEnabled()


def test_edited_values_are_returned(qtbot):
    d = _make(qtbot, {"t_act": AxisRange()})
    auto, y_min, y_max = d._rows["t_act"]
    auto.setChecked(False)
    y_min.setValue(20.0)
    y_max.setValue(30.0)
    assert d.get_ranges() == {"t_act": AxisRange(False, 20.0, 30.0)}


def test_accept_refused_for_fixed_min_not_below_max(qtbot, monkeypatch):
    from ppc.ui.widgets.plot import axis_range_dialog
    warnings = []
    monkeypatch.setattr(axis_range_dialog.QMessageBox, "warning",
                        lambda parent, title, text: warnings.append(text))
    d = _make(qtbot, {"t_act": AxisRange(False, 50.0, 50.0)})

    d.accept()

    assert d.result() != AxisRangeDialog.DialogCode.Accepted
    assert warnings == ["Min must be less than Max for: t_act"]


def test_accept_ignores_min_max_of_auto_fields(qtbot):
    d = _make(qtbot, {"t_act": AxisRange(True, 50.0, 10.0)})
    d.accept()
    assert d.result() == AxisRangeDialog.DialogCode.Accepted
