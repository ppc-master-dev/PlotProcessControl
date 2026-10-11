# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief InfluxDB Line Contract Family — type markers for the data shapes in the PPC bus.

## @defgroup contracts Contracts
## @brief The data shapes that flow through the PPC signal bus.
##
## All of them derive from the InfluxDB Line Protocol:
## - ContractDict is the full parsed LP record — the bus boundary between Connectors and Processors.
## - FieldSample is one numeric field resolved out of the dict with its timestamp — the shape Filters emit.
## - TextSample is the same for a string field — the shape Text Filters emit.
## - SetPoint is one field without a timestamp going back toward the device — the shape QtInputTemplate emits.
##
## Modules declare which shape(s) they consume and produce via class attributes:
## @code
##   input_type  = ContractDict   # shape this module consumes
##   output_type = FieldSample    # shape this module produces
## @endcode
##
## None means the attribute is not relevant for that direction (e.g. a pure sink has no output_type).
## Whether a module is a sink, a source or both follows from these two attributes alone — there is
## no separate declaration for it.
##
## The managers wire by Entry Point group, not by declared type. ModuleLoader checks each class's
## declaration against its group's expected contract at load time and skips mismatches, so a
## loaded module's declaration always matches how it is wired.

from collections.abc import Mapping


## @brief Marker for the internal {fields + timestamp} dict — InfluxDB LP-compatible bus boundary.
## Produced by Connectors via dataReady, consumed by Processors (QtDataFilter, QtCsvWriter).
## @note Used only as an input_type/output_type class attribute value, compared by identity
## ('is') — by ModuleLoader's load-time contract check and by the managers sorting modules by
## role. Never instantiated — carries no data itself. For the actual runtime
## shape of the data passed to process(), see ContractPayload below.
## @ingroup contracts
class ContractDict:
    pass


## @brief Runtime shape of one ContractDict record: field name -> value, plus a "time" key.
## Value type reflects InfluxDB Line Protocol's typed fields (see InfluxParser.parse()):
## int (i-suffix), bool (true/false literals), float (plain numbers), or str (quoted strings).
## @note Mapping, not dict — process() only ever reads records, and dict's value type is
## invariant (a dict[str, float] argument would not be accepted otherwise, since dict permits
## writes; Mapping is read-only and therefore covariant in the value type).
## @ingroup contracts
ContractPayload = Mapping[str, int | float | bool | str]


## @brief Marker for a single resolved field: (field: str, timestamp: float, value: float).
## Produced by QtDataFilter via filterOutput, consumed by QtPlotTemplate and QtInputTemplate (display side).
## @ingroup contracts
class FieldSample:
    pass


## @brief Marker for a single resolved string field: (field: str, timestamp: float, value: str).
## Produced by QtTextFilter via filterOutput — the text counterpart of FieldSample.
## @ingroup contracts
class TextSample:
    pass


## @brief Marker for an outgoing setpoint: (field: str, value: float).
## Produced by QtInputTemplate via valueOutput, consumed by Connector.send().
## @ingroup contracts
class SetPoint:
    pass
