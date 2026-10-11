# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Shared QInputDialog boilerplate for widgets' "Rename..."-style menu actions.

from PySide6.QtWidgets import QInputDialog


## @brief Prompt for a new name via QInputDialog.getText().
## @note Applying the result is left to the caller — it legitimately differs per widget (a
## plain attribute for QtPlotTemplate/QtDisplayBoard, QtInputTemplate.set_name() which also
## updates a visible label). Only the dialog boilerplate itself is identical across all three.
## @param parent  Parent widget for the modal dialog.
## @param current Current name, pre-filled as the dialog's starting text.
## @param title   Dialog window title.
## @param label   Prompt label shown above the text field.
## @return The entered text, or None if the dialog was cancelled or the text was empty.
def prompt_new_name(parent, current: str, title: str = "Rename", label: str = "Name:") -> str | None:
    text, ok = QInputDialog.getText(parent, title, label, text=current)
    if ok and text:
        return text
    return None
