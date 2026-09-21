# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Shared interface contract for all UI element modules (Plot/Input/DisplayBoard).

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QMenu

## @brief Interface contract for all UI element modules, discovered via Entry Points
## ("ppc.ui_elements") and owned by UiElementManager (see @ref managers).
## @note Not a formal `abc.ABC` — `QtInputTemplate`/`QtDisplayBoard` are `QWidget` subclasses,
## `QtPlotTemplate` is a `pg.PlotWidget` subclass; `abc.ABCMeta` conflicts with PySide6's `QObject`
## metaclass on Qt-facing subclasses. `Connector` and `Processor` solved the identical conflict
## via `__init_subclass__` instead of `abc.ABC` — this mirrors that pattern. Supersedes a
## `FieldConsumer` Protocol that once stood in for this class: structural typing was a reasonable
## substitute for not having a real shared base at all, but keeping both once this one exists
## would just be two mechanisms expressing the same contract.
## @ingroup ui
class UiElement:

    input_type   = None  ##< FieldSample for all current UI elements that consume data.
    output_type  = None  ##< SetPoint for elements that also produce output, None for pure sinks.
    capability   = None  ##< "in" or "inout" — set by each subclass.

    ## @note Enforces the interface contract at subclass-definition time, not at instantiation —
    ## same mechanism as Connector/Processor.
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if getattr(cls, 'on_field_sample') is UiElement.on_field_sample:
            raise TypeError(f"{cls.__name__} must implement: on_field_sample")

    ## @brief Receive one field's latest sample. Must be overridden; the base implementation is
    ## an unreachable stub.
    ## @param field     Field name.
    ## @param timestamp Unix timestamp in seconds.
    ## @param value     Numeric value.
    def on_field_sample(self, field: str, timestamp: float, value: float) -> None: ...

    ## @brief Return this element's runtime-configuration QMenu, or None if it has none.
    ## No-op by default; override in subclasses that offer one.
    def get_menu(self) -> "QMenu | None":
        return None
