import pytest
from ppc.controllers.filters.signal_filter import SignalFilter


def test_single_value_returns_itself():
    f = SignalFilter(window=5)
    assert f.update(10.0) == pytest.approx(10.0)


def test_moving_average():
    f = SignalFilter(window=3)
    f.update(0.0)
    f.update(3.0)
    result = f.update(6.0)
    assert result == pytest.approx(3.0)


def test_window_drops_oldest():
    f = SignalFilter(window=2)
    f.update(0.0)
    f.update(10.0)
    result = f.update(20.0)   # window now [10, 20]
    assert result == pytest.approx(15.0)


def test_outlier_rejected():
    f = SignalFilter(window=3, max_delta=5.0)
    f.update(50.0)
    assert f.update(100.0) is None


def test_outlier_does_not_enter_window():
    f = SignalFilter(window=3, max_delta=5.0)
    f.update(50.0)
    f.update(100.0)           # outlier — rejected
    result = f.update(52.0)   # valid delta from last accepted (50)
    assert result == pytest.approx((50.0 + 52.0) / 2)


def test_no_max_delta_accepts_all():
    f = SignalFilter(window=3, max_delta=None)
    f.update(0.0)
    assert f.update(9999.0) == pytest.approx((0.0 + 9999.0) / 2)


def test_reset_clears_state():
    f = SignalFilter(window=3, max_delta=5.0)
    f.update(50.0)
    f.reset()
    # after reset: no last value → no outlier check on first sample
    result = f.update(100.0)
    assert result == pytest.approx(100.0)


def test_first_value_never_rejected():
    f = SignalFilter(window=3, max_delta=1.0)
    assert f.update(999.0) == pytest.approx(999.0)
