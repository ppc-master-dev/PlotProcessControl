# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief InfluxDB Line Contract Family — type markers for the three data shapes in the PPC bus.

## @defgroup contracts Contracts
## @brief The three data shapes that flow through the PPC signal bus.
##
## All three types derive from the InfluxDB Line Protocol:
## - ContractDict is the full parsed LP record — the bus boundary between Connectors and Processors.
## - FieldSample is one field resolved out of the dict with its timestamp — the shape Filters emit.
## - SetPoint is one field without a timestamp going back toward the device — the shape QtInputTemplate emits.
##
## Modules declare which shape(s) they consume and produce via class attributes:
## @code
##   input_type  = ContractDict   # shape this module consumes
##   output_type = FieldSample    # shape this module produces
##   capability  = "inout"        # "in" | "out" | "inout"
## @endcode
##
## None means the attribute is not relevant for that direction (e.g. a pure sink has no output_type).

## @brief Marker for the internal {fields + timestamp} dict — InfluxDB LP-compatible bus boundary.
## Produced by Connectors via dataReady, consumed by Processors (QtDataFilter, QtCsvWriter).
## @ingroup contracts
class ContractDict:
    pass


## @brief Marker for a single resolved field: (field: str, timestamp: float, value: float).
## Produced by QtDataFilter via filterOutput, consumed by QtPlotTemplate and QtInputTemplate (display side).
## @ingroup contracts
class FieldSample:
    pass


## @brief Marker for an outgoing setpoint: (field: str, value: float).
## Produced by QtInputTemplate via valueOutput, consumed by Connector.send().
## @ingroup contracts
class SetPoint:
    pass


## @brief Valid values for the capability class attribute.
VALID_CAPABILITIES: frozenset[str] = frozenset({"in", "out", "inout"})
