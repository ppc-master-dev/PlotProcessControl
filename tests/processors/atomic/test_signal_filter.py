import pytest
from ppc.processors.atomic.signal_filter import SignalFilter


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


def test_window_property_reports_configured_size():
    f = SignalFilter(window=5)
    assert f.window == 5


def test_set_window_changes_size():
    f = SignalFilter(window=5)
    f.set_window(2)
    assert f.window == 2


def test_set_window_clears_accumulated_state():
    f = SignalFilter(window=5, max_delta=5.0)
    f.update(50.0)
    f.set_window(2)
    # after set_window: no last value → no outlier check, no leftover samples in the window
    result = f.update(100.0)
    assert result == pytest.approx(100.0)


def test_set_window_applies_new_size_to_next_samples():
    f = SignalFilter(window=5)
    f.set_window(2)
    f.update(0.0)
    f.update(10.0)
    result = f.update(20.0)   # window now [10, 20] at the new size
    assert result == pytest.approx(15.0)


def test_max_delta_property_reports_configured_threshold():
    f = SignalFilter(window=3, max_delta=5.0)
    assert f.max_delta == pytest.approx(5.0)


def test_max_delta_property_reports_none_when_disabled():
    f = SignalFilter(window=3)
    assert f.max_delta is None


def test_set_max_delta_changes_threshold():
    f = SignalFilter(window=3, max_delta=5.0)
    f.set_max_delta(1.0)
    f.update(50.0)
    assert f.update(52.0) is None   # delta of 2 now exceeds the tightened threshold of 1


def test_set_max_delta_none_disables_outlier_rejection():
    f = SignalFilter(window=3, max_delta=1.0)
    f.update(50.0)
    f.set_max_delta(None)
    result = f.update(9999.0)
    assert result is not None


def test_set_max_delta_does_not_clear_accumulated_state():
    f = SignalFilter(window=3, max_delta=50.0)
    f.update(10.0)
    f.update(20.0)            # delta of 10 within the original threshold — accepted
    f.set_max_delta(1.0)
    result = f.update(19.0)   # delta of 1 from last accepted (20) stays within the new threshold
    assert result == pytest.approx((10.0 + 20.0 + 19.0) / 3)
