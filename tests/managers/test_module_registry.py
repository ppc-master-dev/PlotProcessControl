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
    s.remove("modules/ui_elements")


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
    assert set(s.value("modules/ui_elements")) == {"plot_t_act"}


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
    assert "Add data_filter..." in titles


def test_add_processor_instance_appends_to_instance_list(registry, monkeypatch):
    from ppc.managers import module_registry
    # First getText call is the instance name; PROCESSOR_CONFIG["data_filter"]'s "field"
    # bootstrap kwarg (a str default) is the second — both go through getText.
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower() else ("r_lvl", True)
    )
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (0.0, True))
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])

    registry._add_processor_instance("data_filter")

    instances = read_instances(s, "processors/instances")
    assert {"key": "data_filter_level", "type": "data_filter"} in instances


def test_add_processor_instance_persists_bootstrap_values(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_level", True) if "name" in a[2].lower() else ("r_lvl", True))
    doubles = iter([(0.0, True), (100.0, True)])
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: next(doubles))
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert s.value("data_filter_level/field") == "r_lvl"
    assert float(s.value("data_filter_level/min_val")) == 0.0
    assert float(s.value("data_filter_level/max_val")) == 100.0
    s.remove("data_filter_level")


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


def test_unique_processor_key_finds_next_free_suffix():
    key = ModuleRegistry._unique_processor_key("data_filter", {"data_filter", "data_filter_2"})
    assert key == "data_filter_3"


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
