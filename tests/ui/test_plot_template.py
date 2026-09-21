# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtPlotTemplate.

import pytest
from unittest.mock import MagicMock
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
    assert plot._buffers["t_act"].get_values() == [90.0]
    assert plot._buffers["t_act"].get_times() == [1000.0]


# ── _inject_nan() — one watchdog per field ────────────────────────────────────────

def test_inject_nan_only_affects_the_given_field(plot):
    import math
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_set", 1001.0, 85.0)
    plot._inject_nan("t_act")
    assert math.isnan(plot._buffers["t_act"].get_values()[-1])
    assert plot._buffers["t_set"].get_values()[-1] == pytest.approx(85.0)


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


# ── "Rename..." — get_menu() rebuilds fresh, no cached menu to retitle ────────────

def test_rename_updates_name(plot, monkeypatch):
    from ppc.ui.widgets import plot as plot_module
    monkeypatch.setattr(plot_module, "prompt_new_name", lambda *a, **kw: "New Name")
    plot._open_rename_dialog()
    assert plot._name == "New Name"


def test_rename_cancel_keeps_name(plot, monkeypatch):
    from ppc.ui.widgets import plot as plot_module
    monkeypatch.setattr(plot_module, "prompt_new_name", lambda *a, **kw: None)
    plot._open_rename_dialog()
    assert plot._name == "TestPlot"


def test_next_get_menu_reflects_renamed_title(plot, monkeypatch):
    from ppc.ui.widgets import plot as plot_module
    monkeypatch.setattr(plot_module, "prompt_new_name", lambda *a, **kw: "New Name")
    plot._open_rename_dialog()
    assert plot.get_menu().title() == "New Name"


def test_get_menu_returns_a_fresh_menu_each_call(plot):
    assert plot.get_menu() is not plot.get_menu()


def test_get_menu_reflects_current_auto_range_state(plot):
    plot.get_menu()  # first build — populates _act_range, used by _on_auto_range()
    plot._on_auto_range(False)
    menu = plot.get_menu()
    auto_action = next(a for a in menu.actions() if a.text() == "Auto Range")
    range_action = next(a for a in menu.actions() if a.text() == "Set Range...")
    assert auto_action.isChecked() is False
    assert range_action.isEnabled() is True


# ── "Subscribe to..." dialog ─────────────────────────────────────────────────────

def test_menu_has_subscribe_action(plot):
    titles = [a.text() for a in plot.get_menu().actions() if not a.isSeparator()]
    assert "Subscribe to..." in titles


def test_subscribe_dialog_without_wiring_or_plotted_fields_does_nothing(plot, monkeypatch):
    from ppc.ui.widgets import plot as plot_module
    monkeypatch.setattr(plot_module.MultiSelectDialog, "__init__",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("dialog must not open — no items")))
    plot._open_subscribe_dialog()  # nothing to choose from — must return before constructing


def test_subscribe_dialog_offers_available_and_current_fields(plot, monkeypatch, qtbot):
    from ppc.ui.widgets import plot as plot_module
    plot.on_field_sample("t_act", 1000.0, 90.0)
    wiring = MagicMock()
    wiring.get_available_filter_fields.return_value = ["r_lvl", "t_set"]
    plot.set_wiring(wiring)
    captured = {}

    def fake_init(self, title, label, items, selected, parent=None):
        captured["items"] = items
        captured["selected"] = selected

    monkeypatch.setattr(plot_module.MultiSelectDialog, "__init__", fake_init)
    monkeypatch.setattr(plot_module.MultiSelectDialog, "exec", lambda self: 0)  # Rejected

    plot._open_subscribe_dialog()

    assert captured["items"] == ["r_lvl", "t_act", "t_set"]
    assert captured["selected"] == ["t_act"]


def test_subscribe_dialog_accept_emits_selection_and_clears_plot(plot, monkeypatch, qtbot):
    from ppc.ui.widgets import plot as plot_module
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_module.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_module.MultiSelectDialog, "exec", lambda self: 1)  # Accepted
    monkeypatch.setattr(plot_module.MultiSelectDialog, "get_selected", lambda self: ["r_lvl"])

    with qtbot.waitSignal(plot.subscriptionChanged) as sig:
        plot._open_subscribe_dialog()

    assert sig.args == [["r_lvl"]]
    assert plot.get_fields() == []  # cleared — "t_act" curve is gone


def test_subscribe_dialog_cancel_does_not_clear_or_emit(plot, monkeypatch, qtbot):
    from ppc.ui.widgets import plot as plot_module
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_module.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_module.MultiSelectDialog, "exec", lambda self: 0)  # Rejected

    with qtbot.assertNotEmitted(plot.subscriptionChanged):
        plot._open_subscribe_dialog()

    assert plot.get_fields() == ["t_act"]


def test_field_re_allocates_a_fresh_curve_after_reconfigure(plot, monkeypatch, qtbot):
    from ppc.ui.widgets import plot as plot_module
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_module.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_module.MultiSelectDialog, "exec", lambda self: 1)  # Accepted
    monkeypatch.setattr(plot_module.MultiSelectDialog, "get_selected", lambda self: ["r_lvl"])
    plot._open_subscribe_dialog()

    plot.on_field_sample("r_lvl", 1001.0, 42.0)

    assert plot.get_fields() == ["r_lvl"]
    assert plot._buffers["r_lvl"].get_values() == [42.0]


# ── _clear_plot() — reset for both axes ──────────────────────────────────────────

def test_clear_plot_removes_watchdogs(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    watchdog = plot._watchdogs["t_act"]
    plot._clear_plot()
    assert plot._watchdogs == {}
    assert not watchdog.isActive()


def test_clear_plot_tears_down_right_axis(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)
    assert plot._right_vb is not None
    plot._clear_plot()
    assert plot._right_vb is None
    assert plot._right_label == ""


def test_clear_plot_then_ensure_right_axis_connects_sync_exactly_once(plot, monkeypatch):
    # Regression guard: without disconnecting sigResized in _clear_plot(), a second
    # subscribe cycle would leave _sync_right_view() connected twice, so a single emit
    # would fire it twice. Patch at the class level so both connect() calls (before and
    # after _clear_plot()) pick up the counting wrapper.
    from ppc.ui.widgets.plot import QtPlotTemplate
    calls = []
    original = QtPlotTemplate._sync_right_view

    def counting(self):
        calls.append(1)
        original(self)

    monkeypatch.setattr(QtPlotTemplate, "_sync_right_view", counting)

    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)   # first _ensure_right_axis()
    plot._clear_plot()
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 42.0)   # second _ensure_right_axis()
    calls.clear()  # ignore the two connect-time calls already inside _ensure_right_axis()

    assert plot.plotItem is not None and plot.plotItem.vb is not None
    plot.plotItem.vb.sigResized.emit(plot.plotItem.vb)

    assert calls == [1]


def test_clear_plot_resets_y_label(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot._clear_plot()
    assert plot._y_label == ""
