# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for InfluxParser.

import logging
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


## @note A line whose fields are all malformed is rejected — a record with nothing but a
## timestamp would still reach the CSV writer as an empty row.
def test_all_fields_empty_is_rejected(parser):
    assert parser.parse("m field= 1000000000000000000") == {}


# ── Malformed lines ────────────────────────────────────────────────────────────

## @note The third section used to be read as a timestamp, fail, and be replaced by the wall
## clock — the second field disappeared without a trace.
def test_missing_comma_between_fields_is_rejected(parser):
    assert parser.parse("m t_act=91.5 t_set=98") == {}
    assert parser.parse("m t_act=91.5 t_set=98 1000000000000000000") == {}


@pytest.mark.parametrize("payload", [
    "m,t_act=91.5",                    # no space before the field set
    "m  t_act=91.5",                   # double space
    " t_act=91.5",                     # empty measurement after strip -> one section
    ",host=a t_act=91.5",              # empty measurement name
    "m t_act=91.5 abc",                # timestamp not an integer
    "m t_act=91.5 1.5e18",
    "m t_act=1\nm t_act=2",            # two lines in one payload
])
def test_structural_errors_reject_the_line(parser, payload):
    assert parser.parse(payload) == {}
    assert parser.get_measurement_name() is None


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "1_000", "1.2.3", "5x", "i"])
def test_values_outside_lp_grammar_drop_only_that_field(parser, raw):
    result = parser.parse(f"m bad={raw},good=1.5")
    assert "bad" not in result
    assert result["good"] == pytest.approx(1.5)


## @note An unclosed quote swallows everything after it, so it is a structural error, not a
## single bad field.
def test_unclosed_quote_rejects_the_line(parser):
    assert parser.parse('m bad="open,good=1.5') == {}


def test_empty_field_key_is_dropped(parser):
    result = parser.parse("m =5,good=1.5")
    assert "" not in result
    assert result["good"] == pytest.approx(1.5)


def test_dropped_fields_are_reported_in_one_warning(parser, caplog):
    with caplog.at_level(logging.WARNING, logger="ppc.influx_parser"):
        parser.parse("m a=nan,b91.5,good=1.5")
    assert len(caplog.records) == 1
    assert "'a=nan'" in caplog.records[0].getMessage()
    assert "'b91.5'" in caplog.records[0].getMessage()


def test_trailing_line_break_is_ignored(parser):
    result = parser.parse('m state="HEATING",t_act=91.5\r\n')
    assert result["state"] == "HEATING"
    assert result["t_act"] == pytest.approx(91.5)


# ── Quoting and escaping ───────────────────────────────────────────────────────

def test_string_field_may_contain_spaces_commas_and_escaped_quotes(parser):
    result = parser.parse('m msg="a, b \\"c\\"",t=1i 1000000000000000000')
    assert result["msg"] == 'a, b "c"'
    assert result["t"] == 1
    assert result["time"] == pytest.approx(1e9)


def test_escaped_separators_in_names_are_unescaped(parser):
    result = parser.parse("my\\ m,ho\\,st=a\\ b f\\ 1=2")
    assert result["f 1"] == pytest.approx(2.0)
    assert parser.get_measurement_name() == {"name": "my m", "ho,st": "a b"}


def test_unsigned_integer(parser):
    result = parser.parse("m count=5u")
    assert result["count"] == 5
    assert isinstance(result["count"], int)
