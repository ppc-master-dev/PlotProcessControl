# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleRegistry.

import pytest
from unittest.mock import patch
from ppc.managers.module_registry import ModuleRegistry
from ppc.platform.app_identity import app_settings, read_instances, write_instances


## @brief Wipe the whole (test-isolated, see tests/conftest.py) settings store around each test —
## instance names are locked against every existing top-level group, so a group one test left
## behind would otherwise make a later test's fixed name prompt loop forever.
@pytest.fixture
def registry(qtbot):
    s = app_settings()
    s.clear()
    reg = ModuleRegistry()
    yield reg
    s.clear()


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


def test_add_processor_instance_appends_to_instance_list(registry, monkeypatch, device_config):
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


def test_add_processor_instance_persists_bootstrap_values(registry, monkeypatch, device_config):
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


def test_add_processor_instance_max_delta_empty_text_stays_disabled(registry, monkeypatch, device_config):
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


def _answers(monkeypatch, *answers):
    from ppc.managers import module_registry
    queue = list(answers)
    prompted = []
    warnings = []
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
                        lambda *a, **kw: prompted.append(kw.get("text")) or queue.pop(0))
    monkeypatch.setattr(module_registry.QMessageBox, "warning",
                        lambda parent, title, text: warnings.append(text))
    return prompted, warnings


def test_add_processor_instance_rejects_duplicate_key_and_reprompts(registry, monkeypatch):
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])
    prompted, warnings = _answers(monkeypatch, ("data_filter", True), ("", False))

    registry._add_processor_instance("data_filter")

    assert warnings == ["'data_filter' is already in use."]
    assert prompted[1] == "data_filter"  # rejected name offered again for editing
    assert read_instances(s, "processors/instances") == [{"key": "data_filter", "type": "data_filter"}]


@pytest.mark.parametrize("name, setup", [
    ("plot_t_act", lambda s: write_instances(s, "ui_elements/instances",
                                             [{"key": "plot_t_act", "type": "plot_t_act"}])),
    ("mqtt", lambda s: None),          # connector type, even without a settings group yet
    ("app", lambda s: s.setValue("app/language", "de")),  # any existing settings group
])
def test_instance_name_is_locked_across_domains_and_settings_groups(registry, monkeypatch, name, setup):
    s = app_settings()
    setup(s)
    write_instances(s, "processors/instances", [])
    _, warnings = _answers(monkeypatch, (name, True), ("", False))

    with patch('ppc.managers.module_registry.ModuleLoader.available', return_value={"mqtt": None}):
        registry._add_processor_instance("csv_writer")

    assert warnings == [f"'{name}' is already in use."]
    assert read_instances(s, "processors/instances") == []
    s.remove("app")


@pytest.mark.parametrize("name", ["a/b", "a\\b", "  "])
def test_instance_name_rejects_slashes_and_empty(registry, monkeypatch, name):
    write_instances(app_settings(), "processors/instances", [])
    _, warnings = _answers(monkeypatch, (name, True), ("", False))

    registry._add_processor_instance("csv_writer")

    assert len(warnings) == 1


def test_instance_name_accepted_after_correction(registry, monkeypatch):
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "csv_writer", "type": "csv_writer"}])
    _answers(monkeypatch, ("csv_writer", True), ("csv_writer_raw", True))

    registry._add_processor_instance("csv_writer")

    assert {"key": "csv_writer_raw", "type": "csv_writer"} in read_instances(s, "processors/instances")
    s.remove("csv_writer_raw")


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

def test_add_processor_instance_emits_processor_added(registry, monkeypatch, qtbot, device_config):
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


# ── "Add ..." with live fields — one instance per selected field ───────────────

class _FakeMultiSelect:
    selected: list[str] = []
    accepted = True

    def __init__(self, *args, **kwargs):
        pass

    def exec(self):
        return self.accepted

    def get_selected(self):
        return list(self.selected)


@pytest.fixture
def fake_multi_select(monkeypatch):
    from ppc.managers import module_registry
    _FakeMultiSelect.selected = []
    _FakeMultiSelect.accepted = True
    monkeypatch.setattr(module_registry, "MultiSelectDialog", _FakeMultiSelect)
    monkeypatch.setattr(module_registry.QInputDialog, "getText", lambda *a, **kw: ("", True))
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (1.0, True))
    monkeypatch.setattr(module_registry.QInputDialog, "getInt", lambda *a, **kw: (3, True))
    return _FakeMultiSelect


def test_add_with_live_fields_creates_one_instance_per_selected_field(registry, fake_multi_select):
    fake_multi_select.selected = ["t_act", "r_lvl"]
    registry.set_field_source(lambda: ["r_lvl", "t_act", "t_set"])
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    instances = read_instances(s, "processors/instances")
    assert instances == [{"key": "data_filter_t_act", "type": "data_filter"},
                         {"key": "data_filter_r_lvl", "type": "data_filter"}]
    assert s.value("data_filter_t_act/field") == "t_act"
    assert s.value("data_filter_r_lvl/field") == "r_lvl"
    assert int(s.value("data_filter_r_lvl/window")) == 3
    for key in ("data_filter_t_act", "data_filter_r_lvl"):
        s.remove(key)


def test_add_with_live_fields_does_not_prompt_for_name_or_field(registry, fake_multi_select, monkeypatch, device_config):
    from ppc.managers import module_registry
    labels = []
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
                        lambda *a, **kw: labels.append(a[2]) or ("", True))
    fake_multi_select.selected = ["t_act"]
    registry.set_field_source(lambda: ["t_act"])
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert labels == ["max_delta (empty = disabled):"]
    s.remove("data_filter_t_act")


def test_add_with_live_fields_suffixes_key_already_taken(registry, fake_multi_select):
    fake_multi_select.selected = ["t_act"]
    registry.set_field_source(lambda: ["t_act"])
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter_t_act", "type": "data_filter"}])

    registry._add_processor_instance("data_filter")

    keys = [inst["key"] for inst in read_instances(s, "processors/instances")]
    assert keys == ["data_filter_t_act", "data_filter_t_act_2"]
    s.remove("data_filter_t_act_2")


def test_add_with_live_fields_emits_processor_added_per_instance(registry, fake_multi_select, qtbot):
    fake_multi_select.selected = ["t_act", "r_lvl"]
    registry.set_field_source(lambda: ["r_lvl", "t_act"])
    write_instances(app_settings(), "processors/instances", [])
    emitted = []
    registry.processorAdded.connect(lambda key, type_: emitted.append((key, type_)))

    registry._add_processor_instance("data_filter")

    assert emitted == [("data_filter_t_act", "data_filter"), ("data_filter_r_lvl", "data_filter")]
    for key, _ in emitted:
        app_settings().remove(key)


@pytest.mark.parametrize("accepted, selected", [(False, ["t_act"]), (True, [])])
def test_add_with_live_fields_cancel_or_empty_selection_persists_nothing(
        registry, fake_multi_select, qtbot, accepted, selected):
    fake_multi_select.accepted = accepted
    fake_multi_select.selected = selected
    registry.set_field_source(lambda: ["t_act"])
    s = app_settings()
    write_instances(s, "processors/instances", [])

    with qtbot.assertNotEmitted(registry.processorAdded):
        registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == []


def test_add_without_live_fields_falls_back_to_name_prompt(registry, fake_multi_select, monkeypatch, device_config):
    from ppc.managers import module_registry
    monkeypatch.setattr(
        module_registry.QInputDialog, "getText",
        lambda *a, **kw: ("data_filter_manual", True) if "name" in a[2].lower()
        else ("", True) if "max_delta" in a[2].lower()
        else ("p_brew", True)
    )
    registry.set_field_source(lambda: [])
    s = app_settings()
    write_instances(s, "processors/instances", [])

    registry._add_processor_instance("data_filter")

    assert read_instances(s, "processors/instances") == [{"key": "data_filter_manual", "type": "data_filter"}]
    assert s.value("data_filter_manual/field") == "p_brew"
    s.remove("data_filter_manual")


# ── "Remove ..." — explicit, confirmed removal ─────────────────────────────────────

def _proc_menu_with(registry, instances):
    write_instances(app_settings(), "processors/instances", instances)
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"data_filter": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()
    return next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "Processors")


def test_instance_rows_are_overview_only_not_checkable(registry):
    proc_menu = _proc_menu_with(registry, [{"key": "data_filter", "type": "data_filter"}])
    row = next(a for a in proc_menu.actions() if a.text() == "data_filter")
    assert not row.isCheckable()
    assert not row.isEnabled()


@pytest.mark.parametrize("instances, enabled", [
    ([{"key": "data_filter", "type": "data_filter"}], True),
    ([], False),
])
def test_remove_action_enabled_only_with_instances(registry, instances, enabled):
    proc_menu = _proc_menu_with(registry, instances)
    act = next(a for a in proc_menu.actions() if a.text() == "Remove Processor...")
    assert act.isEnabled() == enabled


@pytest.fixture
def fake_remove_dialogs(monkeypatch):
    from ppc.managers import module_registry
    state = {"accepted": True, "selected": [], "answer": module_registry.QMessageBox.StandardButton.Yes}

    class FakeMultiSelect:
        def __init__(self, title, label, items, selected, parent=None, max_selected=None):
            state["items"] = items

        def exec(self):
            return state["accepted"]

        def get_selected(self):
            return state["selected"]

    monkeypatch.setattr(module_registry, "MultiSelectDialog", FakeMultiSelect)
    monkeypatch.setattr(module_registry.QMessageBox, "question", lambda *a, **kw: state["answer"])
    return state


def test_remove_dialog_removes_and_emits_each_confirmed_instance(registry, fake_remove_dialogs):
    s = app_settings()
    write_instances(s, "processors/instances",
                    [{"key": "data_filter", "type": "data_filter"},
                     {"key": "data_filter_t_set", "type": "data_filter"},
                     {"key": "csv_writer", "type": "csv_writer"}])
    fake_remove_dialogs["selected"] = ["data_filter", "csv_writer"]
    removed = []
    registry.processorRemoved.connect(removed.append)

    registry._open_remove_dialog("processors/instances", "Remove Processor...",
                                 registry._remove_processor_instance)

    assert fake_remove_dialogs["items"] == ["data_filter", "data_filter_t_set", "csv_writer"]
    assert removed == ["data_filter", "csv_writer"]
    assert read_instances(s, "processors/instances") == [{"key": "data_filter_t_set", "type": "data_filter"}]


@pytest.mark.parametrize("accepted, selected, confirmed", [
    (False, ["data_filter"], True),   # dialog cancelled
    (True, [], True),                 # nothing selected
    (True, ["data_filter"], False),   # confirmation declined
])
def test_remove_dialog_aborts_without_removing(registry, fake_remove_dialogs, qtbot,
                                               accepted, selected, confirmed):
    from ppc.managers import module_registry
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "data_filter", "type": "data_filter"}])
    fake_remove_dialogs.update(accepted=accepted, selected=selected)
    if not confirmed:
        fake_remove_dialogs["answer"] = module_registry.QMessageBox.StandardButton.No

    with qtbot.assertNotEmitted(registry.processorRemoved):
        registry._open_remove_dialog("processors/instances", "Remove Processor...",
                                     registry._remove_processor_instance)

    assert read_instances(s, "processors/instances") == [{"key": "data_filter", "type": "data_filter"}]


def test_remove_ui_element_action_emits_ui_element_removed(registry, fake_remove_dialogs):
    write_instances(app_settings(), "ui_elements/instances",
                    [{"key": "plot_t_act", "type": "plot_t_act"}])
    with patch('ppc.managers.module_registry.ModuleLoader.available',
               side_effect=[{"mqtt": None}, {"csv_writer": None}, {"plot_t_act": None}]):
        menu = registry.get_menu()
    ui_menu = next(a.menu() for a in menu.actions() if a.menu() and a.menu().title() == "UI Elements")
    fake_remove_dialogs["selected"] = ["plot_t_act"]
    removed = []
    registry.uiElementRemoved.connect(removed.append)

    next(a for a in ui_menu.actions() if a.text() == "Remove UI Element...").trigger()

    assert removed == ["plot_t_act"]


# ── new UI Element instances get a distinguishable display name ────────────────────

def test_add_ui_element_seeds_name_with_instance_key(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText", lambda *a, **kw: ("plot_2", True))
    s = app_settings()
    write_instances(s, "ui_elements/instances", [{"key": "plot_t_act", "type": "plot_t_act"}])

    registry._add_ui_element_instance("plot_t_act")

    assert s.value("plot_2/name") == "plot_2"
    s.remove("plot_2")


def test_add_ui_element_keeps_prompted_name(registry, monkeypatch):
    from ppc.managers import module_registry
    monkeypatch.setattr(module_registry.QInputDialog, "getText",
                        lambda *a, **kw: ("input_2", True) if "instance" in a[2].lower()
                        else ("Pressure", True))
    monkeypatch.setattr(module_registry.QInputDialog, "getDouble", lambda *a, **kw: (1.0, True))
    s = app_settings()
    write_instances(s, "ui_elements/instances", [])

    registry._add_ui_element_instance("input_t_set")

    assert s.value("input_2/name") == "Pressure"
    s.remove("input_2")
