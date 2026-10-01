# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for QtDisplayBoard.

import pytest
from unittest.mock import MagicMock
from ppc.platform.app_identity import app_settings
from ppc.ui.abc.ui_element import UiElement
from ppc.ui.widgets.display_board import QtDisplayBoard


@pytest.fixture
def board(qtbot):
    w = QtDisplayBoard(name="TestBoard")
    qtbot.addWidget(w)
    return w


# ── construction ────────────────────────────────────────────────────────────────

def test_no_fields_at_construction(board):
    assert board.get_fields() == []


# ── lazy row allocation ──────────────────────────────────────────────────────────

def test_on_field_sample_creates_row_on_first_call(board):
    board.on_field_sample("t_act", 1000.0, 90.0)
    assert "t_act" in board.get_fields()


def test_on_field_sample_second_field_creates_second_row(board):
    board.on_field_sample("t_act", 1000.0, 90.0)
    board.on_field_sample("t_set", 1001.0, 85.0)
    assert set(board.get_fields()) == {"t_act", "t_set"}


def test_on_field_sample_same_field_twice_no_duplicate_row(board):
    board.on_field_sample("t_act", 1000.0, 90.0)
    board.on_field_sample("t_act", 1001.0, 91.0)
    assert board.get_fields().count("t_act") == 1


# ── no history — only the latest value is kept ────────────────────────────────────

def test_on_field_sample_shows_latest_value_only(board):
    board.on_field_sample("t_act", 1000.0, 90.0)
    board.on_field_sample("t_act", 1001.0, 91.0)
    assert board._value_labels["t_act"].text() == "91.00"


# ── contract shape ────────────────────────────────────────────────────────────────

def test_display_board_satisfies_ui_element(board):
    assert isinstance(board, UiElement)


def test_display_board_has_no_output_type(board):
    assert board.output_type is None


def test_display_board_get_menu_returns_a_menu(board):
    assert board.get_menu() is not None


# ── "Rename..." — get_menu() rebuilds fresh, no cached menu to retitle ────────────

def test_rename_updates_name(board, monkeypatch):
    from ppc.ui.widgets import display_board
    monkeypatch.setattr(display_board, "prompt_new_name", lambda *a, **kw: "New Name")
    board._open_rename_dialog()
    assert board._name == "New Name"


def test_rename_cancel_keeps_name(board, monkeypatch):
    from ppc.ui.widgets import display_board
    monkeypatch.setattr(display_board, "prompt_new_name", lambda *a, **kw: None)
    board._open_rename_dialog()
    assert board._name == "TestBoard"


def test_next_get_menu_reflects_renamed_title(board, monkeypatch):
    from ppc.ui.widgets import display_board
    monkeypatch.setattr(display_board, "prompt_new_name", lambda *a, **kw: "New Name")
    board._open_rename_dialog()
    assert board.get_menu().title() == "New Name"


def test_get_menu_returns_a_fresh_menu_each_call(board):
    assert board.get_menu() is not board.get_menu()


# ── "Subscribe to..." dialog ─────────────────────────────────────────────────────

def test_menu_has_subscribe_action(board):
    titles = [a.text() for a in board.get_menu().actions()]
    assert "Subscribe to..." in titles


def _fake_dialog(monkeypatch, accepted, selected, captured=None):
    from ppc.ui.widgets import display_board

    def fake_init(self, title, label, items, preselected, parent=None, max_selected=None):
        if captured is not None:
            captured.update(items=items, selected=preselected, max_selected=max_selected)

    monkeypatch.setattr(display_board.MultiSelectDialog, "__init__", fake_init)
    monkeypatch.setattr(display_board.MultiSelectDialog, "exec", lambda self: int(accepted))
    monkeypatch.setattr(display_board.MultiSelectDialog, "get_selected", lambda self: selected)


def test_subscribe_dialog_offers_available_and_current_fields_capped(board, monkeypatch):
    board.on_field_sample("t_act", 1000.0, 90.0)
    wiring = MagicMock()
    wiring.get_available_filter_fields.return_value = ["r_lvl", "t_set"]
    board.set_wiring(wiring)
    captured = {}
    _fake_dialog(monkeypatch, False, [], captured)

    board._open_subscribe_dialog()

    assert captured == {"items": ["r_lvl", "t_act", "t_set"], "selected": ["t_act"],
                        "max_selected": 50}


def test_subscribe_dialog_without_wiring_or_fields_does_nothing(board, monkeypatch):
    from ppc.ui.widgets import display_board
    monkeypatch.setattr(display_board.MultiSelectDialog, "__init__",
        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("dialog must not open — no items")))
    board._open_subscribe_dialog()


def test_subscribe_dialog_emits_selected_field_list(board, monkeypatch, qtbot):
    board.on_field_sample("t_act", 1000.0, 90.0)
    _fake_dialog(monkeypatch, True, ["t_act", "r_lvl"])
    with qtbot.waitSignal(board.subscriptionChanged) as sig:
        board._open_subscribe_dialog()
    assert sig.args == [["t_act", "r_lvl"]]


def test_subscribe_dialog_cancel_emits_nothing(board, monkeypatch, qtbot):
    board.on_field_sample("t_act", 1000.0, 90.0)
    _fake_dialog(monkeypatch, False, ["t_act"])
    with qtbot.assertNotEmitted(board.subscriptionChanged):
        board._open_subscribe_dialog()


# ── reconfigure clears stale rows (found live: an unsubscribed field stayed frozen) ─

def test_subscribe_dialog_clears_stale_field_no_longer_subscribed(board, monkeypatch):
    board.on_field_sample("t_act", 1000.0, 90.0)
    _fake_dialog(monkeypatch, True, ["r_lvl"])

    board._open_subscribe_dialog()

    assert "t_act" not in board.get_fields()
    assert "t_act" not in board._value_labels


def test_subscribe_dialog_cancel_does_not_clear_existing_rows(board, monkeypatch):
    board.on_field_sample("t_act", 1000.0, 90.0)
    _fake_dialog(monkeypatch, False, ["r_lvl"])

    board._open_subscribe_dialog()

    assert "t_act" in board.get_fields()


def test_field_re_allocates_a_fresh_row_after_reconfigure(board, monkeypatch):
    board.on_field_sample("t_act", 1000.0, 90.0)
    _fake_dialog(monkeypatch, True, ["r_lvl"])
    board._open_subscribe_dialog()

    board.on_field_sample("r_lvl", 1001.0, 42.0)

    assert board.get_fields() == ["r_lvl"]
    assert board._value_labels["r_lvl"].text() == "42.00"


# ── configChanged ──────────────────────────────────────────────────────────────────

def test_rename_emits_config_changed(board, monkeypatch, qtbot):
    from ppc.ui.widgets import display_board
    monkeypatch.setattr(display_board, "prompt_new_name", lambda *a, **kw: "New Name")
    with qtbot.waitSignal(board.configChanged, timeout=1000):
        board._open_rename_dialog()


# ── load_settings() / save_settings() ───────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(board, qtbot):
    board._module_key = "display_board_test"
    board._name = "Reservoir Board"
    s = app_settings()
    board.save_settings(s)

    other = QtDisplayBoard(name="placeholder")
    qtbot.addWidget(other)
    other._module_key = "display_board_test"
    other.load_settings(s)

    assert other._name == "Reservoir Board"
    s.remove("display_board_test")


def test_load_settings_keeps_constructor_default_when_nothing_persisted(board):
    s = app_settings()
    s.remove(board.settings_group)
    board.load_settings(s)
    assert board._name == "TestBoard"
