# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ProcessingManager.

import logging
import pytest
from unittest.mock import MagicMock, patch
from ppc.managers.processing_manager import ProcessingManager
from ppc.contracts import FieldSample, TextSample


@pytest.fixture
def manager(qtbot):
    mock_filter = MagicMock()
    mock_filter.output_type = FieldSample
    mock_filter.get_field.return_value = "t_act"
    mock_filter.get_menu.return_value = None  # neutral default — real QMenu only where a
    # test opts in (test_collect_menus_wraps_contributed_menus_under_processing), so
    # _refresh_menu() (runs from add_instance()/remove_instance() too, not just
    # collect_menus()) never hands PySide6's addMenu() something that isn't a real QMenu.
    mock_writer = MagicMock()
    mock_writer.output_type = None
    mock_writer.get_menu.return_value = None
    with patch('ppc.managers.processing_manager.ModuleLoader.instantiate_instances',
               return_value=[mock_filter, mock_writer]):
        mgr = ProcessingManager()
        yield mgr, mock_filter, mock_writer


# ── process() ──────────────────────────────────────────────────────────────────

def test_process_fans_out_to_every_processor(manager):
    mgr, mock_filter, mock_writer = manager
    payload = {"t_act": 90.0, "time": 1000.0}
    mgr.process(payload)
    mock_filter.process.assert_called_once_with(payload)
    mock_writer.process.assert_called_once_with(payload)


def test_process_failing_processor_does_not_starve_the_next_one(manager, caplog):
    # The first processor raises; the second must still get the record, and the failure
    # must be logged with its traceback instead of propagating to the connector.
    mgr, mock_filter, mock_writer = manager
    mock_filter.process.side_effect = ValueError("boom")
    payload = {"t_act": 90.0, "time": 1000.0}
    with caplog.at_level(logging.ERROR, logger='ppc.processing_manager'):
        mgr.process(payload)
    mock_writer.process.assert_called_once_with(payload)
    assert "boom" in caplog.text
    assert caplog.records[-1].exc_info is not None


def test_process_drops_payload_missing_time_key(manager, caplog):
    # A record missing 'time' must never reach any processor.
    mgr, mock_filter, mock_writer = manager
    with caplog.at_level(logging.WARNING, logger='ppc.processing_manager'):
        mgr.process({"t_act": 90.0, "t_set": 95.0})
    mock_filter.process.assert_not_called()
    mock_writer.process.assert_not_called()
    assert "missing minimum required keys" in caplog.text


# ── get_known_incoming_fields() ─────────────────────────────────────────────────

def test_get_known_incoming_fields_empty_before_any_process_call(manager):
    mgr, *_ = manager
    assert mgr.get_known_incoming_fields() == set()


def test_get_known_incoming_fields_accumulates_across_calls(manager):
    mgr, *_ = manager
    mgr.process({"t_act": 90.0, "time": 1000.0})
    mgr.process({"t_set": 93.0, "r_lvl": 42.0, "time": 1001.0})
    assert mgr.get_known_incoming_fields() == {"t_act", "t_set", "r_lvl"}


def test_get_known_incoming_fields_excludes_time_key(manager):
    mgr, *_ = manager
    mgr.process({"t_act": 90.0, "time": 1000.0})
    assert "time" not in mgr.get_known_incoming_fields()


def test_get_known_incoming_fields_ignores_dropped_payload(manager):
    mgr, *_ = manager
    mgr.process({"t_act": 90.0})  # missing 'time' — dropped before reaching the tracker
    assert mgr.get_known_incoming_fields() == set()


# ── get_field_producers() ─────────────────────────────────────────────────────

def test_get_field_producers_excludes_sinks(manager):
    mgr, mock_filter, mock_writer = manager
    producers = mgr.get_field_producers()
    assert mock_filter in producers
    assert mock_writer not in producers


def test_get_field_producers_includes_text_sample_output(manager):
    mgr, *_ = manager
    text_filter = MagicMock()
    text_filter.output_type = TextSample
    mgr._processors.append(text_filter)
    assert text_filter in mgr.get_field_producers()


# ── get_producers_by_field() ──────────────────────────────────────────────────

def test_get_producers_by_field_keyed_by_declared_field(manager):
    mgr, mock_filter, _ = manager
    producers = mgr.get_producers_by_field()
    assert producers["t_act"] is mock_filter


def test_get_producers_by_field_warns_on_duplicate_field(manager, caplog):
    # Two active processors declaring the same field must log a
    # warning naming both, not silently let the second overwrite the first.
    mgr, mock_filter, _ = manager
    dup_filter = MagicMock()
    dup_filter.output_type = FieldSample
    dup_filter.get_field.return_value = "t_act"
    mgr._processors.append(dup_filter)

    with caplog.at_level(logging.WARNING, logger='ppc.processing_manager'):
        producers = mgr.get_producers_by_field()

    assert producers["t_act"] is dup_filter
    assert "duplicate field producer" in caplog.text


# ── collect_menus() ────────────────────────────────────────────────────────────

def test_collect_menus_hides_processing_entry_when_no_processor_has_menu(manager):
    # The "Processing" QMenu is persistent (always the same object, so add_instance()/
    # remove_instance() can refresh it in place) — an empty state hides its menuAction()
    # instead of omitting it from collect_menus()'s return list.
    mgr, mock_filter, mock_writer = manager
    mock_filter.get_menu.return_value = None  # Processor's real ABC default — no processor
    mock_writer.get_menu.return_value = None  # implements a menu here, not "hasattr is False"
    menus = mgr.collect_menus()
    assert len(menus) == 1
    assert menus[0].isEmpty()
    assert not menus[0].menuAction().isVisible()


def test_collect_menus_wraps_contributed_menus_under_processing(manager):
    from PySide6.QtWidgets import QMenu
    mgr, mock_filter, mock_writer = manager
    mock_filter.get_menu.return_value = QMenu("Filter")
    mock_writer.get_menu.return_value = None
    menus = mgr.collect_menus()
    assert len(menus) == 1
    assert menus[0].title() == "Processing"
    assert menus[0].menuAction().isVisible()


# ── load_settings() / save_settings() / get_processors() ────────────────────────

def test_get_processors_returns_all_active_processors(manager):
    mgr, mock_filter, mock_writer = manager
    assert mgr.get_processors() == [mock_filter, mock_writer]


def test_load_settings_calls_load_settings_on_every_processor(manager):
    mgr, mock_filter, mock_writer = manager
    mgr.load_settings()
    mock_filter.load_settings.assert_called_once()
    mock_writer.load_settings.assert_called_once()


def test_save_settings_calls_save_settings_on_every_processor(manager):
    mgr, mock_filter, mock_writer = manager
    mgr.save_settings()
    mock_filter.save_settings.assert_called_once()
    mock_writer.save_settings.assert_called_once()


# ── instance-list seeding persists, doesn't stay in-memory only ─────────────────

def test_seeding_default_instances_persists_them(qtbot):
    # Found live: ModuleRegistry.check_first_run() only ever writes "processors/instances"
    # on a genuine first run (gated on "modules/connectors" existing) — an existing install
    # from before instances never re-runs it. If ProcessingManager's fallback default stayed
    # in-memory only, the first "Add ..." in the Modules menu would read the true (empty)
    # persisted list and silently drop every implicit default, csv_writer included.
    from ppc.platform.app_identity import app_settings, read_instances
    from ppc.config import PROCESSOR_DEFAULTS
    s = app_settings()
    s.remove("processors/instances")

    ProcessingManager()

    persisted = read_instances(s, "processors/instances")
    assert persisted == [{"key": t, "type": t} for t in PROCESSOR_DEFAULTS]
    s.remove("processors/instances")


def test_seeding_is_skipped_when_instances_already_persisted(qtbot):
    from ppc.platform.app_identity import app_settings, read_instances, write_instances
    s = app_settings()
    write_instances(s, "processors/instances", [{"key": "csv_writer", "type": "csv_writer"}])

    ProcessingManager()

    assert read_instances(s, "processors/instances") == [{"key": "csv_writer", "type": "csv_writer"}]
    s.remove("processors/instances")


# ── add_instance() / remove_instance() — live add/remove ────────────────────────

def test_add_instance_appends_loads_settings_and_returns_new_processor(manager):
    mgr, *_ = manager
    new_proc = MagicMock()
    new_proc.get_menu.return_value = None  # add_instance() refreshes the menu
    with patch('ppc.managers.processing_manager.ModuleLoader.instantiate_instances',
               return_value=[new_proc]) as mock_instantiate:
        result = mgr.add_instance("data_filter_level", "data_filter")

    args, _ = mock_instantiate.call_args
    assert args[0] == 'ppc.processors'
    assert args[1] == [{"key": "data_filter_level", "type": "data_filter"}]
    assert result is new_proc
    new_proc.get_menu.assert_called_once()  # menu refreshed — new instance's own menu
    # would be reachable without a restart, even though this stand-in returns None


def test_add_instance_makes_new_processors_menu_reachable_without_restart(manager):
    # The actual point of _refresh_menu() firing from add_instance(): a live-added
    # processor's own config menu (e.g. QtDataFilter's "Set Field...") must show up in
    # ProcessingManager's persistent "Processing" QMenu right away, not just on next restart.
    from PySide6.QtWidgets import QMenu
    mgr, *_ = manager
    new_proc = MagicMock()
    new_proc.get_menu.return_value = QMenu("Filter (r_lvl)")
    with patch('ppc.managers.processing_manager.ModuleLoader.instantiate_instances',
               return_value=[new_proc]):
        mgr.add_instance("data_filter_level", "data_filter")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Filter (r_lvl)" in submenu_titles
    assert new_proc in mgr.get_processors()
    new_proc.load_settings.assert_called_once()


def test_add_instance_returns_none_for_unknown_type(manager):
    mgr, mock_filter, mock_writer = manager
    with patch('ppc.managers.processing_manager.ModuleLoader.instantiate_instances', return_value=[]):
        result = mgr.add_instance("bogus", "bogus_type")

    assert result is None
    assert mgr.get_processors() == [mock_filter, mock_writer]


def test_remove_instance_drops_matching_key_and_returns_it(manager):
    mgr, mock_filter, mock_writer = manager
    mock_filter._module_key = "data_filter"
    mock_writer._module_key = "csv_writer"

    result = mgr.remove_instance("data_filter")

    assert result is mock_filter
    assert mgr.get_processors() == [mock_writer]


def test_remove_instance_returns_none_when_key_not_found(manager):
    mgr, mock_filter, mock_writer = manager
    mock_filter._module_key = "data_filter"
    mock_writer._module_key = "csv_writer"

    result = mgr.remove_instance("nonexistent")

    assert result is None
    assert mgr.get_processors() == [mock_filter, mock_writer]


def test_remove_instance_drops_its_menu_without_restart(manager):
    # Counterpart to test_add_instance_makes_new_processors_menu_reachable_without_restart —
    # a live-removed processor's config menu must disappear from "Processing" right away too.
    from PySide6.QtWidgets import QMenu
    mgr, mock_filter, mock_writer = manager
    mock_filter._module_key = "data_filter"
    mock_filter.get_menu.return_value = QMenu("Filter (t_act)")

    mgr.remove_instance("data_filter")

    menus = mgr.collect_menus()
    submenu_titles = [a.menu().title() for a in menus[0].actions() if a.menu()]
    assert "Filter (t_act)" not in submenu_titles
