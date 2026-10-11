# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic InfluxDB Line Protocol parser. No Qt dependency.

import re, logging, time

from ppc.contracts import ContractPayload

_FLOAT = re.compile(r'[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?')  ##< LP float — no nan/inf/1_000.
_INT   = re.compile(r'[+-]?\d+i|\d+u')                          ##< LP integer / unsigned integer.
_TIMESTAMP = re.compile(r'[+-]?\d+')
_BOOLS = {'t': True, 'T': True, 'true': True, 'True': True, 'TRUE': True,
          'f': False, 'F': False, 'false': False, 'False': False, 'FALSE': False}
_UNESCAPE = re.compile(r'\\([ ,="\\])')


## @brief Parses InfluxDB Line Protocol payloads into typed Python dicts.
## Returns a flat dict of field→value pairs plus a 'time' key (Unix seconds).
## Returns an empty dict on a malformed line — the caller logs it with the payload.
## @note Two levels of failure: a structural error (wrong number of sections, a bad timestamp,
## no valid field at all) rejects the whole line; a single malformed field value only drops that
## field, the rest of the line still goes through — the other values are real measurements.
## @ingroup connectors
class InfluxParser:
    ## @brief Start with no cached measurement name.
    def __init__(self):
        self._measurement_name = None
        self._log = logging.getLogger('ppc.influx_parser')




    ## @brief Returns the measurement name dict from the last parse() call, or None if it failed.
    def get_measurement_name(self):
        return self._measurement_name


    ## @brief Parse an InfluxDB Line Protocol string into a typed dict.
    ## @param payload Raw MQTT payload string.
    ## @return Dict of field→value pairs with 'time' key, or {} on a malformed line.
    def parse(self, payload: str) -> ContractPayload:
        self._measurement_name = None  # avoid returning a stale name from a previous successful parse

        line = payload.strip()
        if "\n" in line:
            return self._reject("more than one line", payload)

        sections = self._split(line, " ")
        if not 2 <= len(sections) <= 3 or not all(sections):
            return self._reject("expected 'measurement fields [timestamp]' separated by single spaces",
                                payload)

        header = self._split(sections[0], ",")
        if not header[0]:
            return self._reject("empty measurement name", payload)

        data_dict = self._parse_fields(sections[1], payload)
        if not data_dict:
            return self._reject("no valid field", payload)

        if len(sections) == 3:
            if not _TIMESTAMP.fullmatch(sections[2]):
                reason = "missing ',' between fields?" if "=" in sections[2] else "invalid timestamp"
                return self._reject(reason, payload)
            # timestamp is nanoseconds in InfluxDB Line Protocol — convert to seconds
            data_dict['time'] = int(sections[2]) / 1e9
        else:
            data_dict['time'] = time.time()

        self._measurement_name = {'name': self._unescape(header[0])}
        for tag in header[1:]:
            key, sep, value = tag.partition("=")
            if sep:
                self._measurement_name[self._unescape(key)] = self._unescape(value)
        return data_dict




    ## @brief Parse the comma-separated field set; malformed fields are dropped and reported in
    ## one warning per line, not one per field.
    def _parse_fields(self, field_set: str, payload: str) -> dict[str, int | float | bool | str]:
        fields: dict[str, int | float | bool | str] = {}
        dropped: list[str] = []
        for entry in self._split(field_set, ","):
            key, sep, raw_value = entry.partition("=")
            value = self._parse_value(raw_value) if sep and key else None
            if value is None:
                dropped.append(entry)
            else:
                fields[self._unescape(key)] = value
        if dropped and fields:
            self._log.warning("dropped malformed field(s) %s in: %s",
                              ", ".join(map(repr, dropped)), payload)
        return fields


    ## @brief Convert one raw field value by LP type rules, or None if it matches none of them.
    @staticmethod
    def _parse_value(raw: str) -> int | float | bool | str | None:
        if _INT.fullmatch(raw):
            return int(raw[:-1])
        if _FLOAT.fullmatch(raw):
            return float(raw)
        if raw in _BOOLS:
            return _BOOLS[raw]
        if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
            return _UNESCAPE.sub(r'\1', raw[1:-1])
        return None




    ## @brief Split on sep wherever it is neither backslash-escaped nor inside a quoted string
    ## field value — a string field may contain spaces and commas.
    @staticmethod
    def _split(text: str, sep: str) -> list[str]:
        parts, start, i, quoted = [], 0, 0, False
        while i < len(text):
            c = text[i]
            if c == "\\":
                i += 2
                continue
            if c == '"':
                quoted = not quoted
            elif c == sep and not quoted:
                parts.append(text[start:i])
                start = i + 1
            i += 1
        parts.append(text[start:])
        return parts


    ## @brief Remove Line Protocol backslash escapes from a measurement, tag or field name.
    @staticmethod
    def _unescape(text: str) -> str:
        return _UNESCAPE.sub(r'\1', text)

    ## @brief Log why a line was rejected at debug level and return {} — Pipeline already logs
    ## every rejected payload as an error, this adds the reason to the debug log file.
    def _reject(self, reason: str, payload: str) -> ContractPayload:
        self._log.debug("rejected (%s): %r", reason, payload)
        return {}
