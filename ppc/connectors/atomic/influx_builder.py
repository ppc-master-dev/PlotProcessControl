# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic InfluxDB Line Protocol field string builder for outgoing MQTT messages.

## @brief Builds outgoing InfluxDB Line Protocol payloads (Python side), measurement-prefixed.
## Fluent interface: call set() for each field, then build() to get the payload string.
## @ingroup connectors
class InfluxBuilder:

    ## @param measurement Measurement name prefixed to every build() call, e.g. "input" —
    ## required, not defaulted, mirroring config.py's CONNECTOR_CONFIG single-source-of-truth
    ## convention (T106). Without it, the receiving side's InfluxParser (Python and Arduino
    ## both require a measurement + space to separate it from the field list) can never parse
    ## the payload — this was silently broken until T122's rig first exercised send() end to end.
    def __init__(self, measurement: str):
        self._measurement = measurement
        self._fields = {}

    ## @brief Add or overwrite a field. Returns self for chaining.
    ## @param key   Field name.
    ## @param value Numeric value; formatted to 2 decimal places.
    def set(self, key: str, value: float) -> 'InfluxBuilder':
        self._fields[key] = value
        return self

    ## @brief Serialize all fields to an InfluxDB-compatible line, measurement-prefixed.
    ## @return e.g. "input t_set=93.50,shots=1.00"; empty string if no fields were set.
    def build(self) -> str:
        fields = ",".join(f"{key}={value:.2f}" for key, value in self._fields.items())
        return f"{self._measurement} {fields}" if fields else ""

    ## @brief Clear all fields. Call after build() before reuse.
    def reset(self):
        self._fields = {}
