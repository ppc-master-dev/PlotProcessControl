# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Shared interface contract for all UI element modules (Plot/Input/DisplayBoard).

from typing import TYPE_CHECKING
from ppc.contracts import FieldSample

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
    accepted_samples: tuple[type, ...] = (FieldSample,)  ##< Every sample shape Wiring may
    ## connect to on_field_sample() — input_type is the one ModuleLoader checks, this is the full
    ## set. Numeric only by default; an element that can show text adds TextSample.

    _module_key: str | None = None  ##< Set by ModuleLoader.instantiate_instances() to this
    ## instance's unique settings identity (the Entry Point type for single-instance bootstraps,
    ## or the instance key for multi-instance types). None for directly-constructed instances
    ## (e.g. in tests) — settings_group falls back to a class-derived name in that case.
    _module_type: str | None = None  ##< Set by instantiate_instances() to the Entry Point type
    ## key this instance was created from (e.g. "plot_t_act" for both a "plot_t_act" and a
    ## "plot_t_act_2" instance). None for single-instance-per-key modules and direct
    ## construction, where the distinction between "key" and "type" doesn't arise.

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
    ## @param value     Numeric value; a str for elements whose accepted_samples include TextSample.
    def on_field_sample(self, field: str, timestamp: float, value: float) -> None: ...




    ## @brief Return this element's runtime-configuration QMenu, or None if it has none.
    ## No-op by default; override in subclasses that offer one.
    def get_menu(self) -> "QMenu | None":
        return None




    ## @brief Group name this element owns within QSettings. Defaults to its Entry Point key
    ## (stable across a rename of whatever configurable state the element holds), falling back
    ## to a class-derived name for instances not created via ModuleLoader.
    @property
    def settings_group(self) -> str:
        return self._module_key or type(self).__name__.lower()


    ## @brief Read this element's settings from its own QSettings group and apply them.
    ## No-op by default; override in subclasses that persist settings.
    ## @note Not type-hinted as QSettings — this file is Qt-free, same reasoning as Processor.
    def load_settings(self, s) -> None: ...


    ## @brief Write this element's current settings to its own QSettings group.
    ## No-op by default; override in subclasses that persist settings.
    def save_settings(self, s) -> None: ...
