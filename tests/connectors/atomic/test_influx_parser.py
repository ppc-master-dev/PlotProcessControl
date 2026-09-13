# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for InfluxParser.

import pytest
from ppc.connectors.atomic.influx_parser import InfluxParser


@pytest.fixture
def parser():
    return InfluxParser()

def test_valid(parser):

    happy_path = "measurments temperature=97.5,level=99i,state=\"active\" 1778061600000000000"

    result = parser.parse(happy_path)

    assert result["temperature"] == 97.5
    assert result["level"] == 99
    assert result["state"]== "active"
    assert result["time"] == pytest.approx(1778061600.0, abs=1e-3)

    assert isinstance(result["temperature"], float)
    assert isinstance(result["level"], int)
    assert isinstance(result["state"], str)
    assert isinstance(result["time"], float)


@pytest.mark.parametrize("payload", [
    "measurements temperature97.5,level99i,state\"active\" 1778061600000000000",  # no "=" anywhere
    "measurmentstemperature=97.5,level=99i,state=\"active\"1778061600000000000",  # no space separators
    "",
])
def test_invalid_payload_returns_empty_dict(parser, payload):
    assert parser.parse(payload) == {}


def test_partial_equal_skips_only_the_broken_field(parser):
    payload = "measurments temperature=97.5,level99i,state=\"active\" 1778061600000000000"

    result = parser.parse(payload)

    assert result["temperature"] == 97.5
    assert result["state"] == "active"
    assert result["time"] == pytest.approx(1778061600.0, abs=1e-3)
    assert "level" not in result


# ── Bool detection ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("token", ["t", "T", "true", "True", "TRUE"])
def test_bool_true_variants(parser, token):
    result = parser.parse(f"m pump={token} 1000000000000000000")
    assert result["pump"] is True
    assert isinstance(result["pump"], bool)


@pytest.mark.parametrize("token", ["f", "F", "false", "False", "FALSE"])
def test_bool_false_variants(parser, token):
    result = parser.parse(f"m pump={token} 1000000000000000000")
    assert result["pump"] is False
    assert isinstance(result["pump"], bool)


def test_bool_mixed_with_other_types(parser):
    result = parser.parse("m active=t,temperature=93.5,shots=3i 1000000000000000000")
    assert result["active"] is True
    assert isinstance(result["active"], bool)
    assert result["temperature"] == pytest.approx(93.5)
    assert result["shots"] == 3
    assert isinstance(result["shots"], int)


# ── Measurement name and tags ──────────────────────────────────────────────────

def test_measurement_name(parser):
    parser.parse("espresso temp=91.5 1000000000000000000")
    assert parser.get_measurement_name() == {'name': 'espresso'}


def test_tags_not_in_data_dict(parser):
    result = parser.parse("espresso,host=rpi,sensor=1 temp=91.5 1000000000000000000")
    assert "host"   not in result
    assert "sensor" not in result
    assert result["temp"] == pytest.approx(91.5)


def test_tags_in_measurement_name(parser):
    parser.parse("espresso,host=rpi temp=91.5 1000000000000000000")
    name = parser.get_measurement_name()
    assert name['name'] == 'espresso'
    assert name['host'] == 'rpi'


# ── Timestamp handling ─────────────────────────────────────────────────────────

def test_no_timestamp_uses_wall_clock(parser):
    import time
    before = time.time()
    result = parser.parse("espresso temp=91.5")
    after = time.time()
    assert before <= result["time"] <= after
    assert result["temp"] == pytest.approx(91.5)


# ── Corrupted field values ─────────────────────────────────────────────────────

## @note Regression test — raw_value[-1]/[0] previously ran with no empty-string guard,
## so an empty value (e.g. a truncated payload) raised an unhandled IndexError instead of
## being logged and skipped like every other malformed field.
def test_empty_field_value_skipped_without_crashing(parser):
    result = parser.parse("m field=,other=1.5 1000000000000000000")
    assert "field" not in result
    assert result["other"] == pytest.approx(1.5)


def test_all_fields_empty_returns_only_time(parser):
    result = parser.parse("m field= 1000000000000000000")
    assert result == {"time": pytest.approx(1e9)}
