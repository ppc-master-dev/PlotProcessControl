import pytest
from ppc.connectors.atomic.influx_builder import InfluxBuilder


@pytest.fixture
def builder():
    return InfluxBuilder("input")


# ── build() ───────────────────────────────────────────────────────────────────

def test_single_field(builder):
    result = builder.set("t_set", 93.5).build()
    assert result == "input t_set=93.50"


def test_multiple_fields_comma_separated(builder):
    result = builder.set("t_set", 93.5).set("shots", 1.0).build()
    assert result == "input t_set=93.50,shots=1.00"


def test_empty_build(builder):
    assert builder.build() == ""


def test_integer_value_formatted_as_float(builder):
    assert builder.set("shots", 1).build() == "input shots=1.00"


def test_negative_value(builder):
    assert builder.set("offset", -3.5).build() == "input offset=-3.50"


def test_zero_value(builder):
    assert builder.set("pressure", 0).build() == "input pressure=0.00"


# ── set() ─────────────────────────────────────────────────────────────────────

def test_set_returns_self_for_chaining(builder):
    assert builder.set("t_set", 93.5) is builder


def test_set_overwrites_duplicate_key(builder):
    builder.set("t_set", 90.0).set("t_set", 95.0)
    assert builder.build() == "input t_set=95.00"


# ── reset() ───────────────────────────────────────────────────────────────────

def test_reset_clears_fields(builder):
    builder.set("t_set", 93.5)
    builder.reset()
    assert builder.build() == ""


def test_reset_allows_reuse(builder):
    builder.set("t_set", 93.5).build()
    builder.reset()
    builder.set("pressure", 9.0)
    assert builder.build() == "input pressure=9.00"
