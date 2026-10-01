# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for MultiSelectDialog.

from ppc.ui.widgets.multi_select_dialog import MultiSelectDialog


def _make(qtbot, items, selected):
    d = MultiSelectDialog("Title", "Label", items, selected)
    qtbot.addWidget(d)
    return d


# ── construction / pre-selection ─────────────────────────────────────────────────

def test_all_items_added(qtbot):
    d = _make(qtbot, ["t_act", "t_set", "r_lvl"], [])
    assert d._list.count() == 3


def test_preselected_items_are_selected(qtbot):
    d = _make(qtbot, ["t_act", "t_set", "r_lvl"], ["t_set", "r_lvl"])
    assert set(d.get_selected()) == {"t_set", "r_lvl"}


def test_no_preselection_means_nothing_selected(qtbot):
    d = _make(qtbot, ["t_act", "t_set"], [])
    assert d.get_selected() == []


def test_selected_not_in_items_has_no_effect(qtbot):
    d = _make(qtbot, ["t_act", "t_set"], ["not_an_item"])
    assert d.get_selected() == []


# ── get_selected() reflects live selection state ─────────────────────────────────

def test_get_selected_reflects_manual_selection_change(qtbot):
    d = _make(qtbot, ["t_act", "t_set", "r_lvl"], ["t_act"])
    d._list.item(0).setSelected(False)
    d._list.item(2).setSelected(True)
    assert set(d.get_selected()) == {"r_lvl"}


# ── max_selected ─────────────────────────────────────────────────────────────────

def test_selection_beyond_max_is_undone(qtbot):
    d = MultiSelectDialog("Title", "Label", ["a", "b", "c"], ["a", "b"], max_selected=2)
    qtbot.addWidget(d)
    d._list.item(2).setSelected(True)
    assert d.get_selected() == ["a", "b"]


def test_selection_within_max_after_deselect_is_kept(qtbot):
    d = MultiSelectDialog("Title", "Label", ["a", "b", "c"], ["a", "b"], max_selected=2)
    qtbot.addWidget(d)
    d._list.item(0).setSelected(False)
    d._list.item(2).setSelected(True)
    assert d.get_selected() == ["b", "c"]


def test_preselection_beyond_max_is_cut_in_list_order(qtbot):
    d = MultiSelectDialog("Title", "Label", ["a", "b", "c"], ["a", "b", "c"], max_selected=2)
    qtbot.addWidget(d)
    assert d.get_selected() == ["a", "b"]


def test_no_max_means_unbounded(qtbot):
    d = _make(qtbot, ["a", "b", "c"], ["a", "b", "c"])
    assert len(d.get_selected()) == 3
