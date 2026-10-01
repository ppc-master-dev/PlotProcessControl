# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for Wiring mediator.

import logging
from unittest.mock import MagicMock
from ppc.managers.wiring import Wiring


def _make_producer(field: str):
    p = MagicMock()
    p.get_field.return_value = field
    return p


def _make_ui(subscriptions: dict, elements: dict, input_widgets: list | None = None):
    ui = MagicMock()
    ui.get_subscriptions.return_value = subscriptions
    ui.get_elements.return_value = elements
    ui.get_plot_widgets.return_value = list(elements.values())
    ui.get_input_widgets.return_value = input_widgets or []
    return ui


# ── selective filter→plot connection ────────────────────────────────────────────

def test_resolve_connects_subscribed_producer_to_element():
    producer = _make_producer("t_act")
    plot     = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": producer}
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act"]},
        elements={"plot_t_act": plot},
    )

    Wiring(MagicMock(), processing, ui).resolve()

    producer.filterOutput.connect.assert_called_once_with(plot.on_field_sample)


def test_resolve_connects_multiple_fields_to_the_same_element():
    p_act = _make_producer("t_act")
    p_lvl = _make_producer("r_lvl")
    plot  = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": p_act, "r_lvl": p_lvl}
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act", "r_lvl"]},
        elements={"plot_t_act": plot},
    )

    Wiring(MagicMock(), processing, ui).resolve()

    p_act.filterOutput.connect.assert_called_once_with(plot.on_field_sample)
    p_lvl.filterOutput.connect.assert_called_once_with(plot.on_field_sample)


def test_resolve_connects_available_field_and_skips_missing_one_in_same_subscription():
    p_act = _make_producer("t_act")
    plot  = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": p_act}  # r_lvl not active
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act", "r_lvl"]},
        elements={"plot_t_act": plot},
    )

    Wiring(MagicMock(), processing, ui).resolve()

    p_act.filterOutput.connect.assert_called_once_with(plot.on_field_sample)


def test_resolve_does_not_connect_unsubscribed_producer():
    p_act = _make_producer("t_act")
    p_set = _make_producer("t_set")
    plot  = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": p_act, "t_set": p_set}
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act"]},
        elements={"plot_t_act": plot},
    )

    Wiring(MagicMock(), processing, ui).resolve()

    p_act.filterOutput.connect.assert_called_once_with(plot.on_field_sample)
    p_set.filterOutput.connect.assert_not_called()


def test_resolve_skips_missing_producer():
    plot = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {}  # no producers
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act"]},
        elements={"plot_t_act": plot},
    )

    Wiring(MagicMock(), processing, ui).resolve()

    plot.on_field_sample.connect.assert_not_called()


def test_resolve_warns_about_subscribed_field_without_producer(caplog):
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {}
    ui = _make_ui(
        subscriptions={"display_board": ["t_set"]},
        elements={"display_board": MagicMock()},
    )

    with caplog.at_level(logging.WARNING, logger='ppc.wiring'):
        Wiring(MagicMock(), processing, ui).resolve()

    assert "'display_board' subscribes to 't_set'" in caplog.text


# ── input→connector connection ───────────────────────────────────────────────────

def test_resolve_connects_input_to_connector_send():
    inp        = MagicMock()
    connectors = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {}
    ui = MagicMock()
    ui.get_subscriptions.return_value = {}
    ui.get_elements.return_value = {}
    ui.get_input_widgets.return_value = [inp]

    Wiring(connectors, processing, ui).resolve()

    inp.valueOutput.connect.assert_called_once_with(connectors.send)


def test_resolve_no_connections_when_empty():
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {}
    ui = MagicMock()
    ui.get_subscriptions.return_value = {}
    ui.get_elements.return_value = {}
    ui.get_input_widgets.return_value = []

    Wiring(MagicMock(), processing, ui).resolve()


# ── reset() + resolve() — no duplicate connections ───────────────────────────────

def test_reset_then_resolve_connects_exactly_once():
    producer = _make_producer("t_act")
    plot     = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": producer}
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act"]},
        elements={"plot_t_act": plot},
    )

    w = Wiring(MagicMock(), processing, ui)
    w.resolve()
    w.reset()
    w.resolve()

    assert producer.filterOutput.connect.call_count == 2   # once per resolve()
    assert producer.filterOutput.disconnect.call_count == 1  # once on reset()


# ── get_available_filter_fields() / get_available_connector_fields() ────────────

def test_get_available_filter_fields_sorted_from_processing():
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_set": None, "r_lvl": None, "t_act": None}
    ui = _make_ui(subscriptions={}, elements={})

    fields = Wiring(MagicMock(), processing, ui).get_available_filter_fields()

    assert fields == ["r_lvl", "t_act", "t_set"]


def test_get_available_connector_fields_sorted_from_processing():
    processing = MagicMock()
    processing.get_known_incoming_fields.return_value = {"t_set", "r_lvl", "t_act"}
    ui = _make_ui(subscriptions={}, elements={})

    fields = Wiring(MagicMock(), processing, ui).get_available_connector_fields()

    assert fields == ["r_lvl", "t_act", "t_set"]


def test_resolve_twice_without_reset_is_a_noop_with_warning(caplog):
    # T097 point 2: resolve() called again while a previous resolve()'s connections
    # are still live must not duplicate them — no reset() happened in between.
    producer = _make_producer("t_act")
    plot     = MagicMock()
    processing = MagicMock()
    processing.get_producers_by_field.return_value = {"t_act": producer}
    ui = _make_ui(
        subscriptions={"plot_t_act": ["t_act"]},
        elements={"plot_t_act": plot},
    )

    w = Wiring(MagicMock(), processing, ui)
    w.resolve()
    with caplog.at_level(logging.WARNING, logger='ppc.wiring'):
        w.resolve()

    assert producer.filterOutput.connect.call_count == 1
    assert "resolve() called" in caplog.text
