# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Central module configuration — all instance defaults and constructor kwargs in one place.
##
## Each section maps Entry Point keys to constructor kwargs.
## Deliberately device-neutral: no topic, field or tag is preset — a fresh install starts with
## the modules in place but unconfigured, and every device-specific value is set via the menus.
## The "subscribe" key in UI_CONFIG is not a constructor kwarg — it is extracted by
## UiElementManager and used by Wiring to build the connection table.

# --- Connectors ----------------------------------------------------------------

CONNECTOR_DEFAULTS = ["mqtt"]  # "serial" withheld, see its Entry Point in pyproject.toml

CONNECTOR_CONFIG = {
    "mqtt":   {"topic": "", "publish_topic": "", "measurement": "input"},
    # "serial": {"measurement": "input"},
}

# --- Processors ----------------------------------------------------------------

PROCESSOR_DEFAULTS = ["csv_writer", "data_filter"]

# @note PROCESSOR_CONFIG is keyed by TYPE (Entry Point key), not by instance — since T089,
# multiple instances of "data_filter" can exist (e.g. one for t_act, one for a reservoir
# level field), each with its own unique key, created via the Modules menu's "Add data_filter..."
# and configured afterward through the Filter menu's "Set Field.../Set Range...". Every new
# instance of a type starts from these same bootstrap values; per-instance state then diverges
# via QtDataFilter's own load_settings(), not from here.
PROCESSOR_CONFIG = {
    "data_filter": {"field": "", "min_val": None, "max_val": None,
                     "window": 5, "max_delta": None},
    "text_filter": {"field": "", "max_len": 40},
    "csv_writer":  {},
}

# --- UI Elements ---------------------------------------------------------------
# "subscribe" declares which filter field(s) the element listens to for live display —
# always a list, even for a single field. Extracted by UiElementManager; not passed to
# the widget constructor.

UI_DEFAULTS = ["plot_t_act", "input_t_set", "display_board"]

UI_CONFIG = {
    "plot_t_act":     {"subscribe": []},
    "input_t_set":    {"name": "Setpoint"},
    "display_board":  {"name": "Status Board", "subscribe": []},
}
