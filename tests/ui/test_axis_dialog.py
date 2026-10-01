# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for AxisDialog.

import pytest
from ppc.ui.widgets.plot.axis_dialog import AxisMode, AxisSettings, AxisDialog


def _make(qtbot, axes):
    d = AxisDialog(axes)
    qtbot.addWidget(d)
    return d


def _select(mode_box, mode):
    mode_box.setCurrentIndex(mode_box.findData(mode))


def test_get_axes_returns_initial_values_unchanged(qtbot):
    axes = {"t_act": AxisSettings(),
            "r_lvl": AxisSettings(AxisMode.FIXED, 10.0, 60.0, "Level %"),
            "p_brew": AxisSettings(AxisMode.MEAN, 0.0, 100.0, "", 1.5)}
    assert _make(qtbot, axes).get_axes() == axes


def test_label_placeholder_is_the_field_name(qtbot):
    d = _make(qtbot, {"t_act": AxisSettings()})
    assert d._rows["t_act"][0].placeholderText() == "t_act"


@pytest.mark.parametrize("mode, min_max, delta", [
    (AxisMode.AUTO, False, False),
    (AxisMode.FIXED, True, False),
    (AxisMode.MEAN, False, True),
])
def test_only_the_selected_modes_inputs_are_enabled(qtbot, mode, min_max, delta):
    d = _make(qtbot, {"t_act": AxisSettings()})
    _, mode_box, y_min, y_max, delta_box = d._rows["t_act"]
    _select(mode_box, mode)
    assert y_min.isEnabled() == min_max and y_max.isEnabled() == min_max
    assert delta_box.isEnabled() == delta


def test_edited_values_are_returned(qtbot):
    d = _make(qtbot, {"t_act": AxisSettings()})
    label, mode_box, y_min, y_max, delta = d._rows["t_act"]
    label.setText("  Temperature °C ")
    _select(mode_box, AxisMode.MEAN)
    delta.setValue(3.0)
    assert d.get_axes() == {"t_act": AxisSettings(AxisMode.MEAN, 0.0, 100.0, "Temperature °C", 3.0)}


@pytest.mark.parametrize("settings", [
    AxisSettings(AxisMode.FIXED, 50.0, 50.0),
    AxisSettings(AxisMode.MEAN, delta=0.0),
])
def test_accept_refused_for_collapsing_range(qtbot, monkeypatch, settings):
    from ppc.ui.widgets.plot import axis_dialog
    warnings = []
    monkeypatch.setattr(axis_dialog.QMessageBox, "warning",
                        lambda parent, title, text: warnings.append(text))
    d = _make(qtbot, {"t_act": settings})

    d.accept()

    assert d.result() != AxisDialog.DialogCode.Accepted
    assert len(warnings) == 1 and warnings[0].endswith("for: t_act")


def test_accept_ignores_parameters_of_inactive_modes(qtbot):
    d = _make(qtbot, {"t_act": AxisSettings(AxisMode.AUTO, 50.0, 10.0, "", -1.0)})
    d.accept()
    assert d.result() == AxisDialog.DialogCode.Accepted


def test_get_axes_returns_real_axis_mode_members(qtbot):
    # Regression: QComboBox returned item data as plain str — equal to the member, so ==
    # checks passed, but save_settings() crashed on .value in the running app.
    d = _make(qtbot, {"t_act": AxisSettings(), "r_lvl": AxisSettings()})
    _select(d._rows["r_lvl"][1], AxisMode.MEAN)
    modes = [a.mode for a in d.get_axes().values()]
    assert all(type(m) is AxisMode for m in modes)

