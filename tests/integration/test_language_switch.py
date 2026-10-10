# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Integration test: a runtime language switch reaches every module menu of the real
## main window — persistent manager menus, per-instance submenus and the Connector base class.

import pytest
import main as main_module

## Every test here drives a configured install, not a fresh one — see device_config.
## Skipped without compiled translations: .qm files are build output, not in the repository.
pytestmark = [
    pytest.mark.usefixtures("device_config"),
    pytest.mark.skipif(not (main_module._TRANSLATIONS_DIR / "de.qm").exists(),
                       reason="translations/de.qm not compiled (run startup.py --qm-only)"),
]


def _menu_texts(window) -> set[str]:
    texts = set()

    def walk(menu):
        menu.aboutToShow.emit()  # ModuleRegistry fills its submenus on show
        for action in menu.actions():
            texts.add(action.text())
            if action.menu():
                walk(action.menu())

    for action in window.menuBar().actions():
        texts.add(action.text())
        walk(action.menu())
    return texts


@pytest.fixture
def window(clean_settings, qtbot):
    w = main_module.MainWindow()
    qtbot.addWidget(w)
    yield w
    main_module._load_language("en")


def test_switch_to_german_translates_every_module_menu(window, qtbot):
    main_module._load_language("de")
    qtbot.wait(10)

    texts = _menu_texts(window)

    # one per menu owner: registry, each domain manager, Connector base, a processor, a widget
    for german in ("Module", "Verbindung", "Verarbeitung", "Bedienelemente",
                   "Verbinden", "Ausgabeordner öffnen", "Umbenennen..."):
        assert german in texts
    assert "Connect" not in texts


def test_switch_back_to_english(window, qtbot):
    main_module._load_language("de")
    qtbot.wait(10)
    main_module._load_language("en")
    qtbot.wait(10)

    texts = _menu_texts(window)

    assert {"Modules", "Connection", "Processing", "Connect"} <= texts
    assert "Verbinden" not in texts
