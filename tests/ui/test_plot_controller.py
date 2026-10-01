# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtPlotTemplate (controller half — see PlotView for rendering tests).

import pytest
from unittest.mock import MagicMock
from ppc.platform.app_identity import app_settings
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.plot.plot_controller import QtPlotTemplate
from ppc.ui.widgets.plot.axis_range_dialog import AxisRange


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


def test_menu_has_set_range_but_no_plot_wide_auto_range(plot):
    titles = [a.text() for a in plot.get_menu().actions()]
    assert "Set Range..." in titles
    assert "Auto Range" not in titles  # per field now, inside the range dialog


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


# ── _clear_plot() — delegates to view, drops own buffer/watchdog state ────────────

def test_clear_plot_removes_watchdogs(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    watchdog = plot._watchdogs["t_act"]
    plot._clear_plot()
    assert plot._watchdogs == {}
    assert not watchdog.isActive()


def test_clear_plot_removes_buffers(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot._clear_plot()
    assert plot._buffers == {}


def test_clear_plot_clears_the_view(plot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot._clear_plot()
    assert plot._view.get_fields() == []


# ── configChanged ──────────────────────────────────────────────────────────────────

def test_rename_emits_config_changed(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller, "prompt_new_name", lambda *a, **kw: "New Name")
    with qtbot.waitSignal(plot.configChanged, timeout=1000):
        plot._open_rename_dialog()


def _fake_range_dialog(monkeypatch, accepted, result, captured=None):
    from ppc.ui.widgets.plot import plot_controller

    def fake_init(self, ranges, parent=None):
        if captured is not None:
            captured.update(ranges)

    monkeypatch.setattr(plot_controller.AxisRangeDialog, "__init__", fake_init)
    monkeypatch.setattr(plot_controller.AxisRangeDialog, "exec", lambda self: int(accepted))
    monkeypatch.setattr(plot_controller.AxisRangeDialog, "get_ranges", lambda self: result)


def test_range_dialog_without_plotted_fields_does_nothing(plot, monkeypatch, qtbot):
    from ppc.ui.widgets.plot import plot_controller
    monkeypatch.setattr(plot_controller.AxisRangeDialog, "__init__",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("dialog must not open")))
    with qtbot.assertNotEmitted(plot.configChanged):
        plot._open_range_dialog()


def test_range_dialog_offers_each_plotted_field_with_its_range(plot, monkeypatch):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    plot._ranges["r_lvl"] = AxisRange(False, 0.0, 100.0)
    captured = {}
    _fake_range_dialog(monkeypatch, False, {}, captured)

    plot._open_range_dialog()

    assert captured == {"t_act": AxisRange(), "r_lvl": AxisRange(False, 0.0, 100.0)}


def test_range_dialog_applies_per_field_and_emits_config_changed(plot, monkeypatch, qtbot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))
    _fake_range_dialog(monkeypatch, True, {"t_act": AxisRange(True, 0.0, 100.0),
                                           "r_lvl": AxisRange(False, 10.0, 60.0)})

    with qtbot.waitSignal(plot.configChanged, timeout=1000):
        plot._open_range_dialog()

    assert applied == [("t_act", True, 0.0, 100.0), ("r_lvl", False, 10.0, 60.0)]
    assert plot._ranges["r_lvl"] == AxisRange(False, 10.0, 60.0)


def test_range_dialog_cancel_changes_nothing(plot, monkeypatch, qtbot):
    plot.on_field_sample("t_act", 1000.0, 90.0)
    _fake_range_dialog(monkeypatch, False, {"t_act": AxisRange(False, 1.0, 2.0)})
    with qtbot.assertNotEmitted(plot.configChanged):
        plot._open_range_dialog()
    assert "t_act" not in plot._ranges


def test_stored_range_is_reapplied_after_resubscribe(plot, monkeypatch):
    plot._ranges["t_act"] = AxisRange(False, 20.0, 30.0)
    plot.on_field_sample("t_act", 1000.0, 25.0)
    plot._clear_plot()
    applied = []
    monkeypatch.setattr(plot._view, "set_axis_range", lambda *a: applied.append(a))

    plot.on_field_sample("t_act", 1001.0, 25.0)

    assert applied == [("t_act", False, 20.0, 30.0)]


def test_label_dialog_emits_config_changed(plot, monkeypatch, qtbot):
    monkeypatch.setattr(
        "ppc.ui.widgets.plot.plot_controller.QInputDialog.getText",
        lambda *a, **kw: ("Custom", True),
    )
    with qtbot.waitSignal(plot.configChanged, timeout=1000):
        plot._open_label_dialog()


# ── load_settings() / save_settings() ───────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(plot, qtbot):
    plot._module_key = "plot_test"
    plot._name = "Reservoir"
    plot._ranges = {"t_act": AxisRange(False, 5.0, 95.0), "r_lvl": AxisRange()}
    plot._view.set_label("Custom Label")
    s = app_settings()
    plot.save_settings(s)

    other = QtPlotTemplate(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "plot_test"
    other.load_settings(s)

    assert other._name == "Reservoir"
    assert other._ranges == {"t_act": AxisRange(False, 5.0, 95.0), "r_lvl": AxisRange()}
    assert other._view.get_label() == "Custom Label"
    s.remove("plot_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(plot):
    s = app_settings()
    s.remove(plot.settings_group)
    plot.load_settings(s)
    assert plot._name == "TestPlot"
    assert plot._ranges == {}
    assert plot._legacy_range is None


# ── migration: plot-wide range from before per-field ranges ───────────────────────────

def _write_legacy(s, group):
    s.setValue(f"{group}/auto_range", False)
    s.setValue(f"{group}/y_min", 0.0)
    s.setValue(f"{group}/y_max", 130.0)


def test_legacy_plot_wide_range_goes_to_the_first_allocated_field(plot):
    plot._module_key = "plot_legacy"
    s = app_settings()
    _write_legacy(s, "plot_legacy")
    plot.load_settings(s)

    plot.on_field_sample("t_act", 1000.0, 90.0)
    plot.on_field_sample("r_lvl", 1000.0, 40.0)

    assert plot._ranges == {"t_act": AxisRange(False, 0.0, 130.0)}
    assert plot._legacy_range is None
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

    assert other._legacy_range == AxisRange(False, 0.0, 130.0)
    s.remove("plot_legacy")


def test_legacy_keys_are_dropped_once_migrated(plot):
    plot._module_key = "plot_legacy"
    s = app_settings()
    _write_legacy(s, "plot_legacy")
    plot.load_settings(s)
    plot.on_field_sample("t_act", 1000.0, 90.0)

    plot.save_settings(s)

    assert not s.contains("plot_legacy/auto_range")
    assert s.value("plot_legacy/ranges/t_act/y_max") in (130.0, "130.0", "130")
    s.remove("plot_legacy")
