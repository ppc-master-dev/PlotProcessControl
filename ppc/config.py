# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Central module configuration — all instance defaults and constructor kwargs in one place.
##
## Each section maps Entry Point keys to constructor kwargs.
## The "subscribe" key in UI_CONFIG is not a constructor kwarg — it is extracted by
## UiElementManager and used by Wiring to build the connection table.

# --- Connectors ----------------------------------------------------------------

CONNECTOR_DEFAULTS = ["mqtt", "serial"]

CONNECTOR_CONFIG = {
    "mqtt":   {"topic": "diyPressoOne/settings", "send_tags": ["t_set"]},
    "serial": {},
}

# --- Processors ----------------------------------------------------------------

PROCESSOR_DEFAULTS = ["csv_writer", "data_filter"]

PROCESSOR_CONFIG = {
    "data_filter": {"field": "t_act", "min_val": 0.0, "max_val": 130.0},
    "csv_writer":  {},
}

# --- UI Elements ---------------------------------------------------------------
# "subscribe" declares which filter field the element listens to for live display.
# Extracted by UiElementManager; not passed to the widget constructor.

UI_DEFAULTS = ["plot_t_act", "input_t_set"]

UI_CONFIG = {
    "plot_t_act":  {"subscribe": "t_act"},
    "input_t_set": {"name": "Temperature", "tag": "t_set",
                    "min_val": 0.0, "max_val": 130.0},
}
