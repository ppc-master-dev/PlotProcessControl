# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for PlotView (pure rendering — see test_plot_controller.py for buffering/watchdogs/menu).

import pytest
from ppc.ui.widgets.plot.plot_view import PlotView


@pytest.fixture
def view(qtbot):
    v = PlotView(window_sec=600)
    qtbot.addWidget(v)
    return v


# ── construction ────────────────────────────────────────────────────────────────

def test_no_curves_at_construction(view):
    assert view.get_fields() == []


def test_y_label_empty_at_construction(view):
    assert view.get_label() == ""


# ── allocate_curve() — y label ────────────────────────────────────────────────────

def test_y_label_set_on_first_curve(view):
    view.allocate_curve("t_act")
    assert view.get_label() == "t_act"


def test_y_label_not_overwritten_by_second_curve(view):
    view.allocate_curve("t_act")
    view.allocate_curve("t_set")
    assert view.get_label() == "t_act"


def test_set_label_overrides_default(view):
    view.allocate_curve("t_act")
    view.set_label("Temperature")
    assert view.get_label() == "Temperature"


# ── secondary Y axis — second field onward shares one right-side ViewBox ──────────

def test_no_right_axis_for_a_single_field(view):
    view.allocate_curve("t_act")
    assert view._right_vb is None


def test_second_field_creates_right_axis(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._right_vb is not None


def test_first_field_curve_stays_on_main_viewbox(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._curves["t_act"].getViewBox() is view.plotItem.vb


def test_second_field_curve_uses_right_viewbox(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._curves["r_lvl"].getViewBox() is view._right_vb


def test_third_field_shares_the_same_right_viewbox_as_the_second(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    view.allocate_curve("h_pwr")
    assert view._curves["h_pwr"].getViewBox() is view._right_vb


def test_right_axis_label_set_from_second_field(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._right_label == "r_lvl"


def test_right_axis_label_not_overwritten_by_third_field(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    view.allocate_curve("h_pwr")
    assert view._right_label == "r_lvl"


# ── update_curve() ─────────────────────────────────────────────────────────────────

def test_update_curve_sets_curve_data(view):
    view.allocate_curve("t_act")
    view.update_curve("t_act", [1000.0, 1001.0], [90.0, 91.0], now=1001.0)
    x, y = view._curves["t_act"].getData()
    assert list(x) == [1000.0, 1001.0]
    assert list(y) == [90.0, 91.0]


# ── clear() — reset for both axes ──────────────────────────────────────────────────

def test_clear_removes_curves(view):
    view.allocate_curve("t_act")
    view.reset()
    assert view.get_fields() == []


def test_clear_tears_down_right_axis(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._right_vb is not None
    view.reset()
    assert view._right_vb is None
    assert view._right_label == ""


def test_clear_resets_y_label(view):
    view.allocate_curve("t_act")
    view.reset()
    assert view.get_label() == ""


def test_clear_then_ensure_right_axis_connects_sync_exactly_once(view, monkeypatch):
    # Regression guard: without disconnecting sigResized in reset(), a second allocation
    # cycle would leave _sync_right_view() connected twice, so a single emit would fire it
    # twice. Patch at the class level so both connect() calls (before and after reset())
    # pick up the counting wrapper.
    from ppc.ui.widgets.plot.plot_view import PlotView
    calls = []
    original = PlotView._sync_right_view

    def counting(self):
        calls.append(1)
        original(self)

    monkeypatch.setattr(PlotView, "_sync_right_view", counting)

    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")   # first _ensure_right_axis()
    view.reset()
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")   # second _ensure_right_axis()
    calls.clear()  # ignore the two connect-time calls already inside _ensure_right_axis()

    assert view.plotItem is not None and view.plotItem.vb is not None
    view.plotItem.vb.sigResized.emit(view.plotItem.vb)

    assert calls == [1]
