import pytest
from ppc.controllers.parsers.influx_parser import InfluxParser

Testclass = InfluxParser()

def test_valid():

    happy_path = "measurments temperature=97.5,level=99i,state=\"active\" 1778061600000000000"

    result = Testclass.parse(happy_path)

    assert result["temperature"] == 97.5
    assert result["level"] == 99
    assert result["state"]== "active"
    assert result["time"] == pytest.approx(1778061600.0, abs=1e-3)

    assert isinstance(result["temperature"], float)
    assert isinstance(result["level"], int)
    assert isinstance(result["state"], str)
    assert isinstance(result["time"], float)

    assert "temperature" in result
    assert "level" in result
    assert "state" in result
    assert "time" in result

def test_invalid_payload():

    payload_no_equals = "measurements temperature97.5,level99i,state\"active\" 1778061600000000000"
    payload_partial_equal = "measurments temperature=97.5,level99i,state=\"active\" 1778061600000000000"
    payload_no_space = "measurmentstemperature=97.5,level=99i,state=\"active\"1778061600000000000"
    payload_empty = ""

    result = Testclass.parse(payload_no_equals)
    assert result == {}

    result = Testclass.parse(payload_partial_equal)
    assert result["temperature"] == 97.5
    assert result["state"]== "active"
    assert result["time"] == pytest.approx(1778061600.0, abs=1e-3)

    result = Testclass.parse(payload_no_space)
    assert result == {}

    result = Testclass.parse(payload_empty)
    assert result == {}
