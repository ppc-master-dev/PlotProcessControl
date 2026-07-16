# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtPlotTemplate.

import pytest
from ppc.ui.widgets.plot import QtPlotTemplate


@pytest.fixture
def plot(qtbot):
    w = QtPlotTemplate(name="TestPlot")
    qtbot.addWidget(w)
    return w


# ── construction ────────────────────────────────────────────────────────────────

def test_no_curves_at_construction(plot):
    assert plot.get_fields() == []


def test_y_label_empty_at_construction(plot):
    assert plot._y_label == ""


# ── lazy curve allocation ────────────────────────────────────────────────────────

def test_replot_creates_curve_on_first_call(plot):
    plot.replot("t_act", 1000.0, 90.0)
    assert "t_act" in plot.get_fields()


def test_replot_second_field_creates_second_curve(plot):
    plot.replot("t_act", 1000.0, 90.0)
    plot.replot("t_set", 1001.0, 85.0)
    assert set(plot.get_fields()) == {"t_act", "t_set"}


def test_replot_same_field_twice_no_duplicate(plot):
    plot.replot("t_act", 1000.0, 90.0)
    plot.replot("t_act", 1001.0, 91.0)
    assert plot.get_fields().count("t_act") == 1


# ── y label ─────────────────────────────────────────────────────────────────────

def test_y_label_set_on_first_curve(plot):
    plot.replot("t_act", 1000.0, 90.0)
    assert plot._y_label == "t_act"


def test_y_label_not_overwritten_by_second_curve(plot):
    plot.replot("t_act", 1000.0, 90.0)
    plot.replot("t_set", 1001.0, 85.0)
    assert plot._y_label == "t_act"


# ── data integrity ───────────────────────────────────────────────────────────────

def test_replot_stores_value_in_buffer(plot):
    plot.replot("t_act", 1000.0, 90.0)
    assert list(plot._value_buffers["t_act"]) == [90.0]
    assert list(plot._time_buffers["t_act"]) == [1000.0]


# ── _inject_nan() ────────────────────────────────────────────────────────────────

def test_inject_nan_appends_nan_to_all_curves(plot):
    import math
    plot.replot("t_act", 1000.0, 90.0)
    plot.replot("t_set", 1001.0, 85.0)
    plot._inject_nan()
    assert math.isnan(list(plot._value_buffers["t_act"])[-1])
    assert math.isnan(list(plot._value_buffers["t_set"])[-1])


def test_inject_nan_does_nothing_when_no_curves(plot):
    plot._inject_nan()   # must not raise on empty curve dict
    assert plot.get_fields() == []
