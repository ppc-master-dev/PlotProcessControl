# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all processing modules.

## @defgroup processing Processing
## @brief How Processors are built: a Processor (ABC) composes one Qt-free Atomic and runs
## as a parallel fan-out: ProcessingManager.process() pushes each ContractPayload to every
## active Processor in sequence (QtDataFilter conditions one field via SignalFilter;
## QtCsvWriter writes every record via InfluxCsvWriter). An unconditional fan-out over
## Pipes and Filters (POSA Vol. 1) — every active Processor receives the same payload,
## not a sequential A→B→C chain. Active Processors are discovered via Entry Points
## ("ppc.processors") and owned by ProcessingManager (see @ref managers).

from typing import TYPE_CHECKING
from ppc.contracts import ContractPayload

if TYPE_CHECKING:
    from PySide6.QtWidgets import QMenu


## @brief Interface contract for all processing modules. Qt-free.
## Each processor must implement process(). Processors with output carry
## a filterOutput signal and are wired to stage 2 by ProcessingManager.
## Subclasses declare their data contract via class attributes (see @ref contracts):
## @code
##   input_type  = ContractDict   # consumed by process()
##   output_type = FieldSample    # produced via filterOutput (None for sinks)
##   capability  = "in"           # "in" for sinks, "inout" for filters
## @endcode
## @ingroup processing
class Processor:

    input_type  = None  ##< ContractDict for all current processors.
    output_type = None  ##< FieldSample for filters, None for sinks.
    capability  = None  ##< "in" or "inout" — set by each subclass.

    _module_key: str | None = None  ##< Set by ModuleLoader.instantiate()/instantiate_instances()
    ## to this instance's unique settings identity (the Entry Point key, or the instance key for
    ## multi-instance types — see T089). None for directly-constructed instances (e.g. in tests) —
    ## settings_group falls back to a class-derived name in that case.
    _module_type: str | None = None  ##< Set by instantiate_instances() to the Entry Point type
    ## key this instance was created from (e.g. "data_filter" for both a "data_filter" and a
    ## "data_filter_level" instance). None for single-instance-per-key modules and direct
    ## construction, where the distinction between "key" and "type" doesn't arise.

    ## @note Enforces the interface contract at subclass-definition time, not at instantiation.
    ## Used instead of abc.ABCMeta because that metaclass conflicts with PySide6's QObject metaclass
    ## on Qt-facing subclasses (e.g. QtCsvWriter, QtDataFilter).
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if getattr(cls, 'process') is Processor.process:
            raise TypeError(f"{cls.__name__} must implement: process")

    ## @brief Process one record. Must be overridden; the base implementation is an unreachable stub.
    ## @param data ContractPayload — field names as keys plus a "time" key.
    def process(self, data: ContractPayload) -> None: ...

    ## @brief Group name this processor owns within QSettings. Defaults to its Entry Point key
    ## (stable across a rename of whatever configurable state the processor holds), falling back
    ## to the class name for instances not created via ModuleLoader. Override if a different
    ## group name is required.
    @property
    def settings_group(self) -> str:
        return self._module_key or type(self).__name__.lower()

    ## @brief Read this processor's settings from its own QSettings group and apply them.
    ## No-op by default; override in subclasses that persist settings.
    ## @note Not type-hinted as QSettings — this file is Qt-free (see @ref processing) and
    ## Atomic Processors inherit this ABC too; only Qt-facing subclasses import PySide6 at all.
    def load_settings(self, s) -> None: ...

    ## @brief Write this processor's current settings to its own QSettings group.
    ## No-op by default; override in subclasses that persist settings.
    def save_settings(self, s) -> None: ...

    ## @brief Return this processor's runtime-configuration QMenu, or None if it has none.
    ## No-op by default; override in subclasses that offer one.
    def get_menu(self) -> "QMenu | None":
        return None
