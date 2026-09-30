# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Atomic InfluxDB Line Protocol parser. No Qt dependency.

import re, logging, time

from ppc.contracts import ContractPayload

## @brief Parses InfluxDB Line Protocol payloads into typed Python dicts.
## Returns a flat dict of field→value pairs plus a 'time' key (Unix seconds).
## Returns an empty dict on malformed input.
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
    ## @return Dict of field→value pairs with 'time' key, or {} on error.
    def parse(self, payload:str) -> ContractPayload:
        self._measurement_name = None  # avoid returning a stale name from a previous successful parse

        if "=" not in payload:
            return {}

        # negative lookbehind excludes escaped spaces from the split
        subject = re.split(r'(?<!\\) ', payload)

        if len(subject) > 3 or len(subject) < 2:
            return {}

        if "," not in subject[0]:
            self._measurement_name = {'name': subject[0]}
        else:
            sec_list = subject[0].split(",")
            self._measurement_name = {'name': sec_list[0]}
            for elem in sec_list[1:]:
                if "=" not in elem:
                    continue
                sec_elem = elem.split("=", 1)
                self._measurement_name |= {sec_elem[0]: sec_elem[1]}

        sec_subject = subject[1].split(",")
        data_dict: dict[str, int | float | bool | str] = {}

        for subs in sec_subject:
            if "=" not in subs:
                continue

            temp_list = subs.split("=", 1)
            raw_value = temp_list[1]

            if not raw_value:
                self._log.error("Corrupted Data")
                continue

            if raw_value[-1] == 'i':
                int_value = raw_value[0:-1]
                try:
                    data_dict |= {temp_list[0]: int(int_value)}
                except ValueError:
                    self._log.error("Corrupted Data")
                    continue

            elif raw_value in ('t', 'T', 'true', 'True', 'TRUE', 'f', 'F', 'false', 'False', 'FALSE'):
                data_dict |= {temp_list[0]: raw_value[0] in ('t', 'T')}

            else:
                try:
                    data_dict |= {temp_list[0]: float(raw_value)}
                except ValueError:
                    if raw_value[0] == '"' and raw_value[-1] == '"':
                        data_dict |= {temp_list[0]: raw_value[1:-1]}
                    else:
                        self._log.error("Corrupted Data")
                        continue

        # timestamp is nanoseconds in InfluxDB Line Protocol — convert to seconds
        if len(subject) == 3:
            try:
                data_dict |= {'time': float(subject[2]) / 1e9}
            except ValueError:
                data_dict |= {'time': time.time()}
        else:
            data_dict |= {'time': time.time()}

        return data_dict