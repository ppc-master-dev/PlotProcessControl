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

def test_on_field_sample_creates_curve_on_first_call(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    assert "t_act" in plot.get_fields()


def test_on_field_sample_second_field_creates_second_curve(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_set", 1001.0, 85.0)
    assert set(plot.get_fields()) == {"t_act", "t_set"}


def test_on_field_sample_same_field_twice_no_duplicate(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_act", 1001.0, 91.0)
    assert plot.get_fields().count("t_act") == 1


# ── y label ─────────────────────────────────────────────────────────────────────

def test_y_label_set_on_first_curve(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    assert plot._y_label == "t_act"


def test_y_label_not_overwritten_by_second_curve(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_set", 1001.0, 85.0)
    assert plot._y_label == "t_act"


# ── data integrity ───────────────────────────────────────────────────────────────

def test_on_field_sample_stores_value_in_buffer(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    assert list(plot._value_buffers["t_act"]) == [90.0]
    assert list(plot._time_buffers["t_act"]) == [1000.0]


# ── _inject_nan() — one watchdog per field ────────────────────────────────────────

def test_inject_nan_only_affects_the_given_field(plot):
    import math
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_set", 1001.0, 85.0)
    plot._inject_nan("t_act")
    assert math.isnan(list(plot._value_buffers["t_act"])[-1])
    assert list(plot._value_buffers["t_set"])[-1] == pytest.approx(85.0)


def test_each_field_gets_its_own_watchdog_timer(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_set", 1001.0, 85.0)
    assert plot._watchdogs["t_act"] is not plot._watchdogs["t_set"]


def test_no_watchdogs_before_any_on_field_sample(plot):
    assert plot._watchdogs == {}


# ── secondary Y axis — second field onward shares one right-side ViewBox ──────────

def test_no_right_axis_for_a_single_field(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    assert plot._right_vb is None


def test_second_field_creates_right_axis(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    assert plot._right_vb is not None


def test_first_field_curve_stays_on_main_viewbox(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    assert plot._curves["t_act"].getViewBox() is plot.plotItem.vb


def test_second_field_curve_uses_right_viewbox(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    assert plot._curves["r_lvl"].getViewBox() is plot._right_vb


def test_third_field_shares_the_same_right_viewbox_as_the_second(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    plot.on_field_sample("h_pwr", 1000.0, 5.0)
    assert plot._curves["h_pwr"].getViewBox() is plot._right_vb


def test_right_axis_label_set_from_second_field(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    assert plot._right_label == "r_lvl"


def test_right_axis_label_not_overwritten_by_third_field(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    plot.on_field_sample("h_pwr", 1000.0, 5.0)
    assert plot._right_label == "r_lvl"
