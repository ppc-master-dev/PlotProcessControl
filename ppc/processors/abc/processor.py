# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all processing modules.

## @defgroup processing Processing
## @brief How Processors are built: a Processor (ABC) composes one Qt-free Atomic and runs
## as a parallel fan-out: ProcessingManager.process() pushes each ContractDict to every
## active Processor in sequence (QtDataFilter conditions one field via SignalFilter;
## QtCsvWriter writes every record via InfluxCsvWriter). This is a splitter variant of
## Pipes and Filters (POSA Vol. 1), not a sequential A→B→C chain. Active Processors are
## discovered via Entry Points ("ppc.processors") and owned by ProcessingManager (see @ref managers).

from ppc.contracts import ContractDict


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

    ## @note Enforces the interface contract at subclass-definition time, not at instantiation.
    ## Used instead of abc.ABCMeta because that metaclass conflicts with PySide6's QObject metaclass
    ## on Qt-facing subclasses (e.g. QtCsvWriter, QtDataFilter).
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if getattr(cls, 'process') is Processor.process:
            raise TypeError(f"{cls.__name__} must implement: process")

    ## @brief Process one record. Must be overridden; the base implementation is an unreachable stub.
    ## @param data ContractDict — field names as keys plus a "timestamp" key (float, Unix seconds).
    def process(self, data: ContractDict) -> None: ...
