import pytest
from ppc.controllers.filters.Qt_data_filter import QtDataFilter


@pytest.fixture
def filt(qtbot):
    return QtDataFilter("temperature", min_val=0.0, max_val=100.0, window=1, max_delta=None)


# ── Signal emitted ─────────────────────────────────────────────────────────────

def test_valid_value_emits_signal(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"temperature": 50.0, "time": 1000.0})
    field, ts, value = sig.args
    assert field == "temperature"
    assert ts    == pytest.approx(1000.0)
    assert value == pytest.approx(50.0)


def test_moving_average_emitted(qtbot):
    f = QtDataFilter("temperature", 0.0, 100.0, window=2)
    f.process({"temperature": 40.0, "time": 1.0})
    with qtbot.waitSignal(f.filterOutput) as sig:
        f.process({"temperature": 60.0, "time": 2.0})
    assert sig.args[2] == pytest.approx(50.0)


# ── Signal suppressed ──────────────────────────────────────────────────────────

def test_missing_field_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"pressure": 9.0, "time": 1.0})


def test_missing_time_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": 50.0})


def test_non_numeric_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": "hot", "time": 1.0})


def test_below_range_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": -1.0, "time": 1.0})


def test_above_range_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": 101.0, "time": 1.0})


def test_outlier_no_signal(qtbot):
    f = QtDataFilter("temperature", 0.0, 100.0, window=3, max_delta=5.0)
    f.process({"temperature": 50.0, "time": 1.0})
    with qtbot.assertNotEmitted(f.filterOutput):
        f.process({"temperature": 90.0, "time": 2.0})


# ── Boundary values ────────────────────────────────────────────────────────────

def test_value_at_min_boundary_emits(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput):
        filt.process({"temperature": 0.0, "time": 1.0})


def test_value_at_max_boundary_emits(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput):
        filt.process({"temperature": 100.0, "time": 1.0})
