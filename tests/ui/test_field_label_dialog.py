# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for FieldLabelDialog.

from ppc.ui.widgets.field_label_dialog import FieldLabelDialog


def _make(qtbot, labels):
    d = FieldLabelDialog(labels)
    qtbot.addWidget(d)
    return d


def test_get_labels_returns_initial_values_unchanged(qtbot):
    labels = {"t_act": "Temperatur", "r_lvl": ""}
    assert _make(qtbot, labels).get_labels() == labels


def test_placeholder_is_the_field_name(qtbot):
    d = _make(qtbot, {"t_act": ""})
    assert d._edits["t_act"].placeholderText() == "t_act"


def test_edited_labels_are_returned_stripped(qtbot):
    d = _make(qtbot, {"t_act": "", "r_lvl": "Füllstand"})
    d._edits["t_act"].setText("  Temperatur °C ")
    d._edits["r_lvl"].setText("")
    assert d.get_labels() == {"t_act": "Temperatur °C", "r_lvl": ""}
