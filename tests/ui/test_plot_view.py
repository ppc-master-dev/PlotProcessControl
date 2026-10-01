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


# ── axis labels ──────────────────────────────────────────────────────────────────────

def test_each_axis_labelled_with_its_field_on_allocation(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view.getAxis('left').labelText == "t_act"
    assert view.getAxis('right').labelText == "r_lvl"


def test_set_axis_label_targets_that_fields_axis_only(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    view.set_axis_label("r_lvl", "Level %")
    assert view.getAxis('right').labelText == "Level %"
    assert view.getAxis('left').labelText == "t_act"


def test_set_axis_label_renames_the_legend_entry(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    view.set_axis_label("r_lvl", "Füllstand")
    legend = view.plotItem.legend
    assert legend.getLabel(view._curves["r_lvl"]).text == "Füllstand"
    assert legend.getLabel(view._curves["t_act"]).text == "t_act"


def test_set_axis_label_keeps_the_curve_color(view):
    view.allocate_curve("t_act")
    view.set_axis_label("t_act", "Temperature")
    assert view.getAxis('left').labelStyle["color"] == "#dc3232"


# ── one Y axis per field — second field onward gets its own right axis ──────────────

def test_no_extra_axis_for_a_single_field(view):
    view.allocate_curve("t_act")
    assert view._extra_axes == []


def test_first_field_curve_stays_on_main_viewbox(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    assert view._curves["t_act"].getViewBox() is view.plotItem.vb


def test_second_field_uses_builtin_right_axis_with_own_viewbox(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    vb, axis = view._extra_axes[0]
    assert axis is view.getAxis('right')
    assert view._curves["r_lvl"].getViewBox() is vb
    assert vb is not view.plotItem.vb


def test_every_further_field_gets_its_own_viewbox_and_axis(view):
    for field in ("t_act", "r_lvl", "h_pwr", "p_brew"):
        view.allocate_curve(field)
    viewboxes = [vb for vb, _ in view._extra_axes]
    axes = [axis for _, axis in view._extra_axes]
    assert len(set(map(id, viewboxes))) == 3
    assert len(set(map(id, axes))) == 3
    assert [view._curves[f].getViewBox() for f in ("r_lvl", "h_pwr", "p_brew")] == viewboxes


def test_each_extra_axis_is_labelled_with_its_field(view):
    for field in ("t_act", "r_lvl", "h_pwr"):
        view.allocate_curve(field)
    assert [axis.labelText for _, axis in view._extra_axes] == ["r_lvl", "h_pwr"]


def test_axes_are_colored_like_their_curves(view):
    for field in ("t_act", "r_lvl", "h_pwr"):
        view.allocate_curve(field)
    pairs = [(view.getAxis('left'), view._curves["t_act"])] + [
        (axis, view._curves[f]) for (_, axis), f in zip(view._extra_axes, ("r_lvl", "h_pwr"))]
    for axis, curve in pairs:
        assert axis.pen().color() == curve.opts['pen'].color()
        assert axis.textPen().color() == curve.opts['pen'].color()


def test_gap_between_neighboring_right_axes(view, qtbot):
    from ppc.ui.widgets.plot.plot_view import AXIS_GAP_PX
    for field in ("t_act", "r_lvl", "h_pwr", "p_brew"):
        view.allocate_curve(field)
    view.resize(1000, 400)
    view.show()
    qtbot.waitExposed(view)
    rights = [axis for _, axis in view._extra_axes]
    for left_axis, right_axis in zip(rights, rights[1:]):
        gap = right_axis.geometry().left() - left_axis.geometry().right()
        assert gap >= AXIS_GAP_PX - 1


# ── set_axis_range() — each field's axis scales independently ──────────────────────

def test_fixed_range_applies_only_to_that_fields_viewbox(view):
    view.allocate_curve("t_act")
    view.allocate_curve("r_lvl")
    view.set_axis_range("r_lvl", False, 10.0, 60.0)
    vb = view._curves["r_lvl"].getViewBox()
    y_min, y_max = vb.viewRange()[1]
    assert (y_min, y_max) == pytest.approx((8.0, 62.0))  # 10..60 plus 3 % margin (1.5), rounded outward
    assert view.plotItem.vb.autoRangeEnabled()[1]


def test_auto_range_reenabled_per_field(view):
    view.allocate_curve("t_act")
    view.set_axis_range("t_act", False, 0.0, 10.0)
    assert not view.plotItem.vb.autoRangeEnabled()[1]
    view.set_axis_range("t_act", True, 0.0, 10.0)
    assert view.plotItem.vb.autoRangeEnabled()[1]


# ── update_curve() ─────────────────────────────────────────────────────────────────

def test_update_curve_sets_curve_data(view):
    view.allocate_curve("t_act")
    view.update_curve("t_act", [1000.0, 1001.0], [90.0, 91.0], now=1001.0)
    x, y = view._curves["t_act"].getData()
    assert list(x) == [1000.0, 1001.0]
    assert list(y) == [90.0, 91.0]


# ── reset() ────────────────────────────────────────────────────────────────────────

def test_clear_removes_curves(view):
    view.allocate_curve("t_act")
    view.reset()
    assert view.get_fields() == []


def test_clear_tears_down_every_extra_axis(view):
    assert view.plotItem is not None
    layout_items_before = view.plotItem.layout.count()
    for field in ("t_act", "r_lvl", "h_pwr", "p_brew"):
        view.allocate_curve(field)
    view.reset()
    assert view._extra_axes == []
    assert view.plotItem.layout.count() == layout_items_before
    assert not view.getAxis('right').isVisible()


def test_clear_resets_left_axis_label(view):
    view.allocate_curve("t_act")
    view.reset()
    assert view.getAxis('left').labelText == ""


def test_clear_then_reallocate_connects_sync_exactly_once(view, monkeypatch):
    # Regression guard: without disconnecting sigResized in reset(), a second allocation
    # cycle would leave _sync_extra_views() connected twice, so a single emit would fire it
    # twice. Patch at the class level so both connect() calls (before and after reset())
    # pick up the counting wrapper.
    from ppc.ui.widgets.plot.plot_view import PlotView
    calls = []
    original = PlotView._sync_extra_views

    def counting(self):
        calls.append(1)
        original(self)

    monkeypatch.setattr(PlotView, "_sync_extra_views", counting)

    for field in ("t_act", "r_lvl", "h_pwr"):
        view.allocate_curve(field)
    view.reset()
    for field in ("t_act", "r_lvl", "h_pwr"):
        view.allocate_curve(field)
    calls.clear()  # ignore the connect-time calls already inside _add_axis()

    assert view.plotItem is not None and view.plotItem.vb is not None
    view.plotItem.vb.sigResized.emit(view.plotItem.vb)

    assert calls == [1]
