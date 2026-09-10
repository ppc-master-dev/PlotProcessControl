import pytest
from unittest.mock import MagicMock
from ppc.processors.filter.qt_data_filter import QtDataFilter
from ppc.platform.app_identity import app_settings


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


# ── get_menu() ────────────────────────────────────────────────────────────────

def test_menu_has_configure_and_reset_actions(filt):
    titles = [a.text() for a in filt.get_menu().actions() if not a.isSeparator()]
    assert titles == ["Set Field...", "Set Range...", "Reset"]


# ── settings_group ──────────────────────────────────────────────────────────────

def test_settings_group_falls_back_to_field_without_module_key(filt):
    assert filt.settings_group == "filter_temperature"


def test_settings_group_uses_module_key_when_set(filt):
    filt._module_key = "data_filter_level"
    assert filt.settings_group == "data_filter_level"


# ── load_settings() / save_settings() ────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(filt):
    filt._module_key = "data_filter_test"
    filt._field, filt._min_val, filt._max_val = "r_lvl", 0.0, 100.0
    s = app_settings()
    filt.save_settings(s)

    other = QtDataFilter("placeholder", min_val=0.0, max_val=1.0)
    other._module_key = "data_filter_test"
    other.load_settings(s)

    assert (other._field, other._min_val, other._max_val) == ("r_lvl", 0.0, 100.0)
    s.remove("data_filter_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(filt):
    s = app_settings()
    s.remove(filt.settings_group)
    filt.load_settings(s)
    assert (filt._field, filt._min_val, filt._max_val) == ("temperature", 0.0, 100.0)


# ── Set Field.../Set Range... dialogs ────────────────────────────────────────────

def test_set_field_dialog_updates_field_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "r_lvl"


def test_set_field_dialog_resets_signal_filter(filt, monkeypatch):
    from ppc.processors.filter import qt_data_filter
    filt._signal_filter = MagicMock()
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    filt._open_field_dialog()
    filt._signal_filter.reset.assert_called_once()


def test_set_field_dialog_retitles_menu(filt, monkeypatch):
    from ppc.processors.filter import qt_data_filter
    menu = filt.get_menu()
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    filt._open_field_dialog()
    assert menu.title() == "Filter (r_lvl)"


def test_set_field_dialog_cancel_keeps_field(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "temperature"


def test_set_range_dialog_updates_bounds_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    values = iter([(5.0, True), (95.0, True)])
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getDouble", lambda *a, **kw: next(values))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (5.0, 95.0)


def test_set_range_dialog_cancel_on_min_keeps_bounds(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getDouble", lambda *a, **kw: (5.0, False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (0.0, 100.0)
