# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleRegistry.

import pytest
from unittest.mock import patch
from ppc.managers.module_registry import ModuleRegistry
from ppc.platform.app_identity import app_settings, read_instances, write_instances


def _clear(s):
    s.remove("modules/connectors")
    s.remove("processors/instances")
    s.remove("ui_elements/instances")


@pytest.fixture
def registry(qtbot):
    s = app_settings()
    _clear(s)
    reg = ModuleRegistry()
    yield reg
    _clear(s)


# ── check_first_run() ─────────────────────────────────────────────────────────

def test_check_first_run_skips_dialog_when_already_configured(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt"])
    with patch('ppc.managers.module_registry.ModuleSetupDialog') as mock_dialog:
        registry.check_first_run()
        mock_dialog.assert_not_called()


def test_check_first_run_writes_all_available_on_dialog_cancel(registry):
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None, "serial": None}, {"csv_writer": None},
                            {"plot_t_act": None}]), \
         patch('ppc.managers.module_registry.ModuleSetupDialog') as mock_dialog_cls:
        mock_dialog_cls.return_value.exec.return_value = False
        registry.check_first_run()

    s = app_settings()
    assert set(s.value("modules/connectors")) == {"mqtt", "serial"}
    assert read_instances(s, "processors/instances") == [{"key": "csv_writer", "type": "csv_writer"}]
    assert read_instances(s, "ui_elements/instances") == [{"key": "plot_t_act", "type": "plot_t_act"}]


# ── get_menu() ─────────────────────────────────────────────────────────────────

def test_get_menu_includes_ui_elements_submenu(registry):
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"csv_writer": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()

    submenu_titles = [act.menu().title() for act in menu.actions() if act.menu()]
    assert "UI Elements" in submenu_titles


# ── Processors submenu — instances, not types (T089) ────────────────────────────

def test_processors_submenu_shows_one_row_per_instance(registry):
    s = app_settings()
    write_instances(s, "processors/instances",
                     [{"key": "data_filter", "type": "data_filter"},
                      {"key": "data_filter_level", "type": "data_filter"}])
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"data_filter": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()

    proc_menu = next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "Processors")
    titles = [a.text() for a in proc_menu.actions() if not a.isSeparator()]
    assert "data_filter" in titles
    assert "data_filter_level" in titles
    assert "Add data_filter..." in titles  # mocked type has no display_name — falls back to the key


def test_add_action_uses_display_name_when_type_has_one(registry):
    # QtDataFilter.display_name = "Filter" in real code — verified here without importing the
    # real (Qt-heavy) class, via a minimal stand-in that only carries the attribute in question.
    class FakeFilterType:
        display_name = "Filter"

    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"data_filter": FakeFilterType}, {"plot_t_act": None}]):
        menu = registry.get_menu()

    proc_menu = next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "Processors")
    titles = [a.text() for a in proc_menu.actions() if not a.isSeparator()]
    assert "Add Filter..." in titles
    assert "Add data_filter..." not in titles


def test_add_processor_instance_appends_to_instance_list(registry, monkeypatch):
    from ppc.managers import module_registry
    # getText is used for three prompts: instance name, "field" (str bootstrap kwarg) and
    # "max_delta" (None bootstrap kwarg, prompted as free text — empty keeps it disabled).
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower()
        else ("", True) if "max_delta" in a[2].lower()
        else ("r_lvl", True)
    )
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (5, True))
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])

    registry._add_processor_instance("data_filter")

    instances = read_instances(s, "processors/instances")
    assert {"key": "data_filter_level", "type": "data_filter"} in instances


def test_add_processor_instance_persists_bootstrap_values(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower()
        else ("2.5", True) if "max_delta" in a[2].lower()
        else ("r_lvl", True)
    )
    doubles = iter([(0.0, True), (100.0, True)])
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: next(doubles))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (7, True))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert s.value("data_filter_level/field") == "r_lvl"
    assert float(s.value("data_filter_level/min_val")) == 0.0
    assert float(s.value("data_filter_level/max_val")) == 100.0
    assert int(s.value("data_filter_level/window")) == 7
    assert float(s.value("data_filter_level/max_delta")) == 2.5
    s.remove("data_filter_level")


def test_add_processor_instance_max_delta_empty_text_stays_disabled(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower()
        else ("", True) if "max_delta" in a[2].lower()
        else ("r_lvl", True)
    )
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (5, True))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert s.value("data_filter_level/max_delta") == ""
    s.remove("data_filter_level")


def test_add_processor_instance_max_delta_invalid_text_aborts(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower()
        else ("not-a-number", True) if "max_delta" in a[2].lower()
        else ("r_lvl", True)
    )
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (5, True))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == []
    assert not s.contains("data_filter_level/field")


def test_add_processor_instance_cancel_on_bootstrap_value_persists_nothing(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower() else ("r_lvl", True))
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, False))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == []
    assert not s.contains("data_filter_level/field")


def test_add_processor_instance_cancel_does_not_append(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText", lambda *a, **kw: ("data_filter_level", False)
    )
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])

    registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == [{"key": "data_filter", "type": "data_filter"}]


def test_add_processor_instance_rejects_duplicate_key(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText", lambda *a, **kw: ("data_filter", True)
    )
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])

    registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == [{"key": "data_filter", "type": "data_filter"}]


def test_remove_processor_instance_drops_it_and_clears_its_settings(registry):
    s = app_settings()
    write_instances(s, "processors/instances",
                     [{"key": "data_filter", "type": "data_filter"},
                      {"key": "data_filter_level", "type": "data_filter"}])
    s.setValue("data_filter_level/field", "r_lvl")

    registry._remove_processor_instance("data_filter_level")

    assert read_instances(s, "processors/instances") == [{"key": "data_filter", "type": "data_filter"}]
    assert not s.contains("data_filter_level/field")


def test_unique_instance_key_finds_next_free_suffix():
    key = ModuleRegistry._unique_instance_key("data_filter", {"data_filter", "data_filter_2"})
    assert key == "data_filter_3"


# ── UI Elements submenu — instances, not types (T123) ────────────────────────────

def test_ui_elements_submenu_shows_one_row_per_instance(registry):
    s = app_settings()
    write_instances(s, "ui_elements/instances",
                     [{"key": "plot_t_act", "type": "plot_t_act"},
                      {"key": "plot_r_lvl", "type": "plot_t_act"}])
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"csv_writer": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()

    ui_menu = next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "UI Elements")
    titles = [a.text() for a in ui_menu.actions() if not a.isSeparator()]
    assert "plot_t_act" in titles
    assert "plot_r_lvl" in titles
    assert "Add plot_t_act..." in titles  # mocked type has no display_name — falls back to the key


def test_ui_element_add_action_uses_display_name_when_type_has_one(registry):
    # QtPlotTemplate.display_name = "Plot" in real code — same fake-stand-in approach as the
    # Processors-side test above.
    class FakePlotType:
        display_name = "Plot"

    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"csv_writer": None}, {"plot_t_act": FakePlotType}]):
        menu = registry.get_menu()

    ui_menu = next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "UI Elements")
    titles = [a.text() for a in ui_menu.actions() if not a.isSeparator()]
    assert "Add Plot..." in titles
    assert "Add plot_t_act..." not in titles


def test_add_ui_element_instance_appends_to_instance_list(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("plot_r_lvl", True))
    s = app_settings()
    write_instances(s, "ui_elements/instances", [{"key": "plot_t_act", "type": "plot_t_act"}])

    registry._add_ui_element_instance("plot_t_act")

    instances = read_instances(s, "ui_elements/instances")
    assert {"key": "plot_r_lvl", "type": "plot_t_act"} in instances
    s.remove("plot_r_lvl")


def test_add_ui_element_instance_skips_subscribe_bootstrap_prompt(registry, monkeypatch):
    # UI_CONFIG["plot_t_act"] has only a "subscribe" bootstrap kwarg — not a constructor
    # kwarg, list-valued, not promptable via _prompt_bootstrap_value. Must not be persisted
    # as a literal QSettings value, and adding the instance must not crash trying to prompt it.
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("plot_r_lvl", True))
    s = app_settings()
    write_instances(s, "ui_elements/instances", [])

    registry._add_ui_element_instance("plot_t_act")

    assert read_instances(s, "ui_elements/instances") == [{"key": "plot_r_lvl", "type": "plot_t_act"}]
    assert not s.contains("plot_r_lvl/subscribe")
    s.remove("plot_r_lvl")


def test_remove_ui_element_instance_drops_it_and_clears_its_settings(registry):
    s = app_settings()
    write_instances(s, "ui_elements/instances",
                     [{"key": "plot_t_act", "type": "plot_t_act"},
                      {"key": "plot_r_lvl", "type": "plot_t_act"}])
    s.setValue("plot_r_lvl/some_setting", "x")

    registry._remove_ui_element_instance("plot_r_lvl")

    assert read_instances(s, "ui_elements/instances") == [{"key": "plot_t_act", "type": "plot_t_act"}]
    assert not s.contains("plot_r_lvl/some_setting")


# ── _toggle() ──────────────────────────────────────────────────────────────────

def test_toggle_adds_key_when_checked(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt"])
    registry._toggle("modules/connectors", "serial", True)
    assert set(s.value("modules/connectors")) == {"mqtt", "serial"}


def test_toggle_removes_key_when_unchecked(registry):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt", "serial"])
    registry._toggle("modules/connectors", "serial", False)
    assert s.value("modules/connectors") == ["mqtt"]


# ── processorAdded / processorRemoved signals — live add/remove ─────────────────

def test_add_processor_instance_emits_processor_added(registry, monkeypatch, qtbot):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower()
        else ("", True) if "max_delta" in a[2].lower()
        else ("r_lvl", True)
    )
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (5, True))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    with qtbot.waitSignal(registry.processorAdded, timeout=1000) as blocker:
        registry._add_processor_instance("data_filter")

    assert blocker.args == ["data_filter_level", "data_filter"]
    s.remove("data_filter_level")


def test_add_processor_instance_cancel_does_not_emit_processor_added(registry, monkeypatch, qtbot):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText", lambda *a, **kw: ("data_filter_level", False)
    )
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])

    with qtbot.assertNotEmitted(registry.processorAdded):
        registry._add_processor_instance("data_filter")


def test_remove_processor_instance_emits_processor_removed(registry, qtbot):
    s = app_settings()
    write_instances(s, "processors/instances",
                     [{"key": "data_filter", "type": "data_filter"},
                      {"key": "data_filter_level", "type": "data_filter"}])

    with qtbot.waitSignal(registry.processorRemoved, timeout=1000) as blocker:
        registry._remove_processor_instance("data_filter_level")

    assert blocker.args == ["data_filter_level"]


# ── persistent Modules menu refreshes on reopen ──────────────────────────────────

def test_modules_menu_reflects_processor_added_without_a_fresh_get_menu_call(registry):
    def _available(group):
        return {
            'ppc.connectors':  {"mqtt": None},
            'ppc.processors':  {"data_filter": None},
            'ppc.ui_elements': {"plot_t_act": None},
        }[group]

    with patch('ppc.managers.module_registry.ModuleLoader.available', side_effect=_available):
        menu = registry.get_menu()
        proc_menu = next(a.menu() for a in menu.actions()
                          if a.menu() and a.menu().title() == "Processors")
        assert "data_filter_new" not in [a.text() for a in proc_menu.actions()]

        s = app_settings()
        write_instances(s, "processors/instances", [{"key": "data_filter_new", "type": "data_filter"}])
        menu.aboutToShow.emit()

    titles = [a.text() for a in proc_menu.actions() if not a.isSeparator()]
    assert "data_filter_new" in titles
    s.remove("processors/instances")


# ── _toggle_connector() — emits connectorToggled ─────────────────────────────────

def test_toggle_connector_persists_and_emits_when_checked(registry, qtbot):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt"])

    with qtbot.waitSignal(registry.connectorToggled, timeout=1000) as blocker:
        registry._toggle_connector("serial", True)

    assert set(s.value("modules/connectors")) == {"mqtt", "serial"}
    assert blocker.args == ["serial", True]


def test_toggle_connector_persists_and_emits_when_unchecked(registry, qtbot):
    s = app_settings()
    s.setValue("modules/connectors", ["mqtt", "serial"])

    with qtbot.waitSignal(registry.connectorToggled, timeout=1000) as blocker:
        registry._toggle_connector("serial", False)

    assert s.value("modules/connectors") == ["mqtt"]
    assert blocker.args == ["serial", False]
