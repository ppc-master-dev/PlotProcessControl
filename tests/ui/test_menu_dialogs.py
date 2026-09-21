# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for the shared prompt_new_name() rename dialog helper.

from ppc.ui.widgets import menu_dialogs
from ppc.ui.widgets.menu_dialogs import prompt_new_name


def test_accepted_non_empty_returns_text(monkeypatch):
    monkeypatch.setattr(menu_dialogs.QInputDialog, "getText", lambda *a, **kw: ("New Name", True))
    assert prompt_new_name(None, "Old Name") == "New Name"


def test_cancelled_returns_none(monkeypatch):
    monkeypatch.setattr(menu_dialogs.QInputDialog, "getText", lambda *a, **kw: ("New Name", False))
    assert prompt_new_name(None, "Old Name") is None


def test_accepted_empty_text_returns_none(monkeypatch):
    monkeypatch.setattr(menu_dialogs.QInputDialog, "getText", lambda *a, **kw: ("", True))
    assert prompt_new_name(None, "Old Name") is None


def test_current_name_passed_as_prefill(monkeypatch):
    captured = {}

    def fake_get_text(parent, title, label, text=""):
        captured["text"] = text
        return (text, True)

    monkeypatch.setattr(menu_dialogs.QInputDialog, "getText", fake_get_text)
    prompt_new_name(None, "Old Name")
    assert captured["text"] == "Old Name"


def test_title_and_label_are_forwarded(monkeypatch):
    captured = {}

    def fake_get_text(parent, title, label, text=""):
        captured["title"] = title
        captured["label"] = label
        return ("x", True)

    monkeypatch.setattr(menu_dialogs.QInputDialog, "getText", fake_get_text)
    prompt_new_name(None, "Old Name", title="Set Name", label="Display name:")
    assert captured["title"] == "Set Name"
    assert captured["label"] == "Display name:"
