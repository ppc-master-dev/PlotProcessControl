# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtPlotTemplate (controller half — see PlotView for rendering tests).

import pytest
from unittest.mock import MagicMock
from ppc.contracts import FieldSample
from ppc.platform.app_identity import app_settings
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.plot.plot_controller import QtPlotTemplate
from ppc.ui.widgets.plot.axis_dialog import AxisMode, AxisSettings


@pytest.fixture
def plot(qtbot):
    w = QtPlotTemplate(name="TestPlot")
    qtbot.addWidget(w)
    return w


# ── construction ────────────────────────────────────────────────────────────────

def test_no_curves_at_construction(plot):
    assert plot.get_fields() == []


# ── contract shape ────────────────────────────────────────────────────────────────

def test_plot_template_satisfies_ui_element(plot):
    assert isinstance(plot, UiElement)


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


# ── data integrity ───────────────────────────────────────────────────────────────

def test_on_field_sample_stores_value_in_buffer(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    assert plot._buffers["t_act"].get_values() == [90.0]
    assert plot._buffers["t_act"].get_times() == [1000.0]


def test_buffer_covers_the_time_window_at_any_sample_rate(qtbot):
    plot = QtPlotTemplate(name="FastPlot", window_minutes=1)
    qtbot.addWidget(plot)
    for i in range(600):  # 10 Hz for 60 s — the old 1-Hz sample count would keep 6 s
        plot.on_field_sample("t_act", 1000.0 + i / 10, 90.0)
    assert len(plot._buffers["t_act"].get_values()) == 600
    plot.on_field_sample("t_act", 1070.0, 90.0)
    assert plot._buffers["t_act"].get_times()[0] >= 1010.0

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


# ── "Rename..." — get_menu() rebuilds fresh, no cached menu to retitle ────────────

def test_rename_updates_name(plot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    plot._open_rename_dialog()
    assert plot._name == "New Name"


def test_rename_cancel_keeps_name(plot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller, "prompt_new_name", lambda *a, **kw: None)
    plot._open_rename_dialog()
    assert plot._name == "TestPlot"


def test_next_get_menu_reflects_renamed_title(plot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    plot._open_rename_dialog()
    assert plot.get_menu().title() == "New Name"


def test_get_menu_returns_a_fresh_menu_each_call(plot):
    assert plot.get_menu() is not plot.get_menu()


def test_menu_has_axes_instead_of_plot_wide_range_and_label(plot):
    titles = [a.text() for a in plot.get_menu().actions()]
    assert "Axes..." in titles
    for gone in ("Auto Range", "Set Range...", "Set Label..."):  # per field now, in "Axes..."
        assert gone not in titles


# ── "Subscribe to..." dialog ─────────────────────────────────────────────────────

def test_menu_has_subscribe_action(plot):
    titles = [a.text() for a in plot.get_menu().actions() if not a.isSeparator()]
    assert "Subscribe to..." in titles


def test_subscribe_dialog_without_wiring_or_plotted_fields_does_nothing(plot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("dialog must not open — no items")))
    plot._open_subscribe_dialog()  # nothing to choose from — must return before constructing


def test_subscribe_dialog_offers_available_and_current_fields(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    plot.on_field_sample("t_act", 1000.0, 90.0)
    wiring = MagicMock()
    wiring.get_available_filter_fields.return_value = ["r_lvl", "t_set"]
    plot.set_wiring(wiring)
    captured = {}

    def fake_init(self, title, label, items, selected, parent=None, max_selected=None):
        captured["items"] = items
        captured["selected"] = selected
        captured["max_selected"] = max_selected

    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__", fake_init)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "exec", lambda self: 0)  # Rejected

    plot._open_subscribe_dialog()

    assert captured["items"] == ["r_lvl", "t_act", "t_set"]
    assert captured["selected"] == ["t_act"]
    assert captured["max_selected"] == 4  # one per distinct curve color
    wiring.get_available_filter_fields.assert_called_once_with((FieldSample,))  # no text fields


def test_subscribe_dialog_accept_emits_selection_and_clears_plot(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "exec", lambda self: 1)  # Accepted
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "get_selected", lambda self: ["r_lvl"])

    with qtbot.waitSignal(plot.subscriptionChanged) as sig:
        plot._open_subscribe_dialog()

    assert sig.args == [["r_lvl"]]
    assert plot.get_fields() == []  # cleared — "t_act" curve is gone


def test_subscribe_dialog_cancel_does_not_clear_or_emit(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "exec", lambda self: 0)  # Rejected

    with qtbot.assertNotEmitted(plot.subscriptionChanged):
        plot._open_subscribe_dialog()

    assert plot.get_fields() == ["t_act"]


def test_field_re_allocates_a_fresh_curve_after_reconfigure(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    plot.on_field_sample("t_act", 1000.0, 90.0)

    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "exec", lambda self: 1)  # Accepted
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "get_selected", lambda self: ["r_lvl"])
    plot._open_subscribe_dialog()

    plot.on_field_sample("r_lvl", 1001.0, 42.0)

    assert plot.get_fields() == ["r_lvl"]
    assert plot._buffers["r_lvl"].get_values() == [42.0]


# ── _keep_only() — drops unsubscribed fields, rebuilds the view from kept buffers ──

def test_keep_only_nothing_removes_watchdogs(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    watchdog = plot._watchdogs["t_act"]
    plot._keep_only([])
    assert plot._watchdogs == {}
    assert not watchdog.isActive()


def test_keep_only_nothing_removes_buffers(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot._keep_only([])
    assert plot._buffers == {}


def test_keep_only_nothing_clears_the_view(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot._keep_only([])
    assert plot._view.get_fields() == []


def test_keep_only_preserves_history_of_kept_fields(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    plot.on_field_sample("t_act", 1001.0, 91.0)

    plot._keep_only(["t_act"])

    assert plot.get_fields() == ["t_act"]
    assert plot._buffers["t_act"].get_values() == [90.0, 91.0]
    xs, ys = plot._view._curves["t_act"].getData()
    assert list(xs) == [1000.0, 1001.0]
    assert list(ys) == [90.0, 91.0]


def test_keep_only_stops_dropped_watchdogs_and_keeps_kept_ones_running(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    dropped, kept = plot._watchdogs["r_lvl"], plot._watchdogs["t_act"]

    plot._keep_only(["t_act"])

    assert not dropped.isActive()
    assert kept.isActive()
    assert plot._watchdogs == {"t_act": kept}


def test_keep_only_keeps_allocation_order_not_selection_order(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)  # owns the left axis
    plot.on_field_sample("r_lvl", 1000.0, 40.0)

    plot._keep_only(["r_lvl", "t_act"])  # dialog order is alphabetical

    assert plot._view.get_fields() == ["t_act", "r_lvl"]
    assert plot._view.getAxis('left').labelText == "t_act"


def test_keep_only_reapplies_stored_axis_to_kept_fields(plot, monkeypatch):
    plot._axes["t_act"] = AxisSettings(AxisMode.FIXED, 20.0, 30.0)
    plot.on_field_sample("t_act", 1000.0, 25.0)
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot._keep_only(["t_act"])

    assert applied == [("t_act", False, 20.0, 30.0)]


def test_subscribe_accept_keeps_history_of_still_selected_field(plot, monkeypatch):
    from ppc.ui.widgets.plot import plot_controller
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "__init__",
        lambda self, *a, **kw: None)
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "exec", lambda self: 1)  # Accepted
    monkeypatch.setattr(plot_controller.MultiSelectDialog, "get_selected",
        lambda self: ["t_act", "t_set"])

    plot._open_subscribe_dialog()

    assert plot.get_fields() == ["t_act"]  # t_set allocates on its first sample
    assert plot._buffers["t_act"].get_values() == [90.0]


# ── configChanged ──────────────────────────────────────────────────────────────────

def test_rename_emits_config_changed(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    with qtbot.waitSignal(plot.configChanged, timeout=1000):
        plot._open_rename_dialog()


def _fake_axis_dialog(monkeypatch, accepted, result, captured=None):
    from ppc.ui.widgets.plot import plot_controller

    def fake_init(self, axes, parent=None):
        if captured is not None:
            captured.update(axes)

    monkeypatch.setattr(plot_controller.AxisDialog, "__init__", fake_init)
    monkeypatch.setattr(plot_controller.AxisDialog, "exec", lambda self: int(accepted))
    monkeypatch.setattr(plot_controller.AxisDialog, "get_axes", lambda self: result)


def test_range_dialog_without_plotted_fields_does_nothing(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller.AxisDialog, "__init__",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("dialog must not open")))
    with qtbot.assertNotEmitted(plot.configChanged):
        plot._open_axis_dialog()


def test_range_dialog_offers_each_plotted_field_with_its_range(plot, monkeypatch):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    plot._axes["r_lvl"] = AxisSettings(AxisMode.FIXED, 0.0, 100.0)
    captured = {}
    _fake_axis_dialog(monkeypatch, False, {}, captured)

    plot._open_axis_dialog()

    assert captured == {"t_act": AxisSettings(), "r_lvl": AxisSettings(AxisMode.FIXED, 0.0, 100.0)}


def test_range_dialog_applies_per_field_and_emits_config_changed(plot, monkeypatch, qtbot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    applied, labels = [], []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))
    monkeypatch.setattr(plot._view, "set_axis_label", lambda *a: labels.append(a))
    _fake_axis_dialog(monkeypatch, True, {"t_act": AxisSettings(AxisMode.AUTO, 0.0, 100.0, "Temp °C"),
                                          "r_lvl": AxisSettings(AxisMode.FIXED, 10.0, 60.0)})

    with qtbot.waitSignal(plot.configChanged, timeout=1000):
        plot._open_axis_dialog()

    assert applied == [("t_act", True, 0.0, 100.0), ("r_lvl", False, 10.0, 60.0)]
    assert labels == [("t_act", "Temp °C"), ("r_lvl", "r_lvl")]  # empty label = field name
    assert plot._axes["r_lvl"] == AxisSettings(AxisMode.FIXED, 10.0, 60.0)


def test_range_dialog_cancel_changes_nothing(plot, monkeypatch, qtbot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    _fake_axis_dialog(monkeypatch, False, {"t_act": AxisSettings(AxisMode.FIXED, 1.0, 2.0)})
    with qtbot.assertNotEmitted(plot.configChanged):
        plot._open_axis_dialog()
    assert "t_act" not in plot._axes


def test_stored_range_is_reapplied_after_resubscribe(plot, monkeypatch):
    plot._axes["t_act"] = AxisSettings(AxisMode.FIXED, 20.0, 30.0)
    plot.on_field_sample("t_act", 1000.0, 25.0)
    plot._keep_only([])
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot.on_field_sample("t_act", 1001.0, 25.0)

    assert applied == [("t_act", False, 20.0, 30.0)]


# ── load_settings() / save_settings() ───────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(plot, qtbot):
    plot._module_key = "plot_test"
    plot._name = "Reservoir"
    plot._axes = {"t_act": AxisSettings(AxisMode.FIXED, 5.0, 95.0, "Custom Label"), "r_lvl": AxisSettings()}
    s = app_settings()
    plot.save_settings(s)

    other = QtPlotTemplate(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "plot_test"
    other.load_settings(s)

    assert other._name == "Reservoir"
    assert other._axes == {"t_act": AxisSettings(AxisMode.FIXED, 5.0, 95.0, "Custom Label"), "r_lvl": AxisSettings()}
    s.remove("plot_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(plot):
    s = app_settings()
    s.remove(plot.settings_group)
    plot.load_settings(s)
    assert plot._name == "TestPlot"
    assert plot._axes == {}
    assert plot._legacy_axis is None


# ── migration: plot-wide range/label from before per-field axes ───────────────────────────

def _write_legacy(s, group):
    s.setValue(f"{group}/auto_range", False)
    s.setValue(f"{group}/y_min", 0.0)
    s.setValue(f"{group}/y_max", 130.0)
    s.setValue(f"{group}/label", "Temperature")


def test_legacy_plot_wide_range_goes_to_the_first_allocated_field(plot):
    plot._module_key = "plot_legacy"
    s = app_settings()
    _write_legacy(s, "plot_legacy")
    plot.load_settings(s)

    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)

    assert plot._axes == {"t_act": AxisSettings(AxisMode.FIXED, 0.0, 130.0, "Temperature")}
    assert plot._legacy_axis is None
    s.remove("plot_legacy")


def test_legacy_keys_survive_a_save_before_the_first_sample(plot, qtbot):
    plot._module_key = "plot_legacy"
    s = app_settings()
    _write_legacy(s, "plot_legacy")
    plot.load_settings(s)
    plot.save_settings(s)  # e.g. a rename right after startup, no data yet

    other = QtPlotTemplate(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "plot_legacy"
    other.load_settings(s)

    assert other._legacy_axis == AxisSettings(AxisMode.FIXED, 0.0, 130.0, "Temperature")
    s.remove("plot_legacy")


def test_legacy_keys_are_dropped_once_migrated(plot):
    plot._module_key = "plot_legacy"
    s = app_settings()
    _write_legacy(s, "plot_legacy")
    plot.load_settings(s)
    plot.on_field_sample("t_act", 1000.0, 90.0)

    plot.save_settings(s)

    assert not s.contains("plot_legacy/auto_range")
    assert not s.contains("plot_legacy/label")
    assert s.value("plot_legacy/axes/t_act/label") == "Temperature"
    s.remove("plot_legacy")


def test_per_field_ranges_format_is_read_and_merged_with_plot_wide_label(plot):
    # Format shipped briefly before labels moved per field: "ranges/<field>/..." plus a
    # plot-wide "label" that always belonged to the left (first allocated) axis.
    plot._module_key = "plot_ranges"
    s = app_settings()
    s.setValue("plot_ranges/ranges/t_act/auto", False)
    s.setValue("plot_ranges/ranges/t_act/y_min", 0.0)
    s.setValue("plot_ranges/ranges/t_act/y_max", 103.0)
    s.setValue("plot_ranges/ranges/r_lvl/auto", False)
    s.setValue("plot_ranges/ranges/r_lvl/y_min", 0.0)
    s.setValue("plot_ranges/ranges/r_lvl/y_max", 150.0)
    s.setValue("plot_ranges/label", "Temperatur")
    plot.load_settings(s)

    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    plot.save_settings(s)

    assert plot._axes == {"t_act": AxisSettings(AxisMode.FIXED, 0.0, 103.0, "Temperatur"),
                          "r_lvl": AxisSettings(AxisMode.FIXED, 0.0, 150.0)}
    assert not s.contains("plot_ranges/label")
    assert "ranges" not in s.childGroups() or not s.contains("plot_ranges/ranges/t_act/auto")
    assert s.value("plot_ranges/axes/t_act/label") == "Temperatur"
    s.remove("plot_ranges")


# ── Mean ± Δ range mode ────────────────────────────────────────────────────────────────

def test_mean_mode_centers_axis_on_buffered_mean_every_sample(plot, monkeypatch):
    plot._axes["t_act"] = AxisSettings(AxisMode.MEAN, delta=5.0)
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("t_act", 1001.0, 94.0)

    assert applied == [("t_act", False, 85.0, 95.0), ("t_act", False, 87.0, 97.0)]


def test_mean_mode_ignores_gap_markers(plot, monkeypatch):
    import time
    now = time.time()  # the gap marker is stamped with the wall clock — samples must match it
    plot._axes["t_act"] = AxisSettings(AxisMode.MEAN, delta=5.0)
    plot.on_field_sample("t_act", now - 1.0, 90.0)
    plot._inject_nan("t_act")
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot.on_field_sample("t_act", now + 1.0, 94.0)

    assert applied == [("t_act", False, 87.0, 97.0)]


@pytest.mark.parametrize("mode", [AxisMode.AUTO, AxisMode.FIXED])
def test_auto_and_fixed_are_applied_once_not_per_sample(plot, monkeypatch, mode):
    plot._axes["t_act"] = AxisSettings(mode, 0.0, 100.0)
    plot.on_field_sample("t_act", 1000.0, 90.0)
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot.on_field_sample("t_act", 1001.0, 91.0)

    assert applied == []  # a manual pan/zoom must survive the next sample


def test_mode_and_delta_roundtrip(plot, qtbot):
    plot._module_key = "plot_mode"
    plot._axes = {"t_act": AxisSettings(AxisMode.MEAN, 0.0, 100.0, "", 2.5)}
    s = app_settings()
    plot.save_settings(s)

    other = QtPlotTemplate(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "plot_mode"
    other.load_settings(s)

    assert other._axes == {"t_act": AxisSettings(AxisMode.MEAN, 0.0, 100.0, "", 2.5)}
    s.remove("plot_mode")


@pytest.mark.parametrize("auto, mode", [(True, AxisMode.AUTO), (False, AxisMode.FIXED)])
def test_boolean_auto_key_without_mode_is_read_as_mode(plot, auto, mode):
    plot._module_key = "plot_mode"
    s = app_settings()
    s.setValue("plot_mode/axes/t_act/auto", auto)
    plot.load_settings(s)
    assert plot._axes["t_act"].mode == mode
    s.remove("plot_mode")

