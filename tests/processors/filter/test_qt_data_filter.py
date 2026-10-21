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

## @note Silent, not just signal-free — with several Filters on one stream this is the common
## case, and warning on it flooded the log every time another field's record arrived.
def test_missing_field_no_signal_and_no_warning(qtbot, filt, caplog):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"pressure": 9.0, "time": 1.0})
    assert not caplog.records


def test_missing_time_no_signal_but_warns(qtbot, filt, caplog):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": 50.0})
    assert "time" in caplog.text


def test_non_numeric_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": "hot", "time": 1.0})


def test_below_range_no_signal(qtbot, filt):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"temperature": -1.0, "time": 1.0})


@pytest.mark.parametrize("min_val, max_val, value", [
    (None, None, -1e9),
    (None, 100.0, -50.0),
    (0.0, None, 1e9),
])
def test_missing_bound_lets_value_through_on_that_side(qtbot, min_val, max_val, value):
    f = QtDataFilter("temperature", min_val=min_val, max_val=max_val, window=1)
    with qtbot.waitSignal(f.filterOutput) as sig:
        f.process({"temperature": value, "time": 1.0})
    assert sig.args[2] == pytest.approx(value)


def test_remaining_bound_still_applies(qtbot):
    f = QtDataFilter("temperature", min_val=None, max_val=100.0, window=1)
    with qtbot.assertNotEmitted(f.filterOutput):
        f.process({"temperature": 150.0, "time": 1.0})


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
    assert titles == ["Set Field...", "Set Name...", "Set Range...", "Set Window...",
                       "Set Outlier Threshold...", "Reset"]


# ── settings_group ──────────────────────────────────────────────────────────────

def test_settings_group_falls_back_to_field_without_module_key(filt):
    assert filt.settings_group == "filter_temperature"


def test_settings_group_uses_module_key_when_set(filt):
    filt._module_key = "data_filter_level"
    assert filt.settings_group == "data_filter_level"


# ── load_settings() / save_settings() ────────────────────────────────────────────

def test_save_then_load_settings_roundtrip(filt):
    filt._module_key = "data_filter_test"
    filt._name = "Reservoir Level"
    filt._field, filt._min_val, filt._max_val = "r_lvl", 0.0, 100.0
    filt._signal_filter.set_window(7)
    filt._signal_filter.set_max_delta(2.5)
    s = app_settings()
    filt.save_settings(s)

    other = QtDataFilter("placeholder", min_val=0.0, max_val=1.0)
    other._module_key = "data_filter_test"
    other.load_settings(s)

    assert other._name == "Reservoir Level"
    assert (other._field, other._min_val, other._max_val) == ("r_lvl", 0.0, 100.0)
    assert other._signal_filter.window == 7
    assert other._signal_filter.max_delta == pytest.approx(2.5)
    s.remove("data_filter_test")


def test_save_then_load_settings_roundtrip_keeps_max_delta_disabled(filt):
    filt._module_key = "data_filter_test"
    s = app_settings()
    filt.save_settings(s)  # filt's max_delta is None (fixture default)

    other = QtDataFilter("placeholder", min_val=0.0, max_val=1.0, max_delta=99.0)
    other._module_key = "data_filter_test"
    other.load_settings(s)

    assert other._signal_filter.max_delta is None
    s.remove("data_filter_test")


def test_save_then_load_settings_roundtrip_keeps_bounds_disabled(filt):
    filt._module_key = "data_filter_test"
    filt._min_val, filt._max_val = None, None
    s = app_settings()
    filt.save_settings(s)

    other = QtDataFilter("placeholder", min_val=0.0, max_val=1.0)
    other._module_key = "data_filter_test"
    other.load_settings(s)

    assert (other._min_val, other._max_val) == (None, None)
    s.remove("data_filter_test")


## @note A stored window of 0 once made the filter fail on every record (ZeroDivisionError in
## SignalFilter.update()); the profile it came from is not reproducible, the stored value is.
@pytest.mark.parametrize("stored", [0, -3, "abc"])
def test_load_settings_keeps_window_and_warns_on_invalid_stored_window(qtbot, stored, caplog):
    f = QtDataFilter("temperature", min_val=0.0, max_val=100.0, window=3)
    f._module_key = "data_filter_test"
    s = app_settings()
    s.setValue("data_filter_test/window", stored)

    f.load_settings(s)

    assert f._signal_filter.window == 3
    assert "invalid stored window" in caplog.text
    with qtbot.waitSignal(f.filterOutput) as sig:
        f.process({"temperature": 50.0, "time": 1.0})
    assert sig.args[2] == pytest.approx(50.0)
    s.remove("data_filter_test")


def test_load_settings_keeps_constructor_defaults_when_nothing_persisted(filt):
    s = app_settings()
    s.remove(filt.settings_group)
    filt.load_settings(s)
    assert filt._name == "Filter"
    assert (filt._field, filt._min_val, filt._max_val) == ("temperature", 0.0, 100.0)
    assert filt._signal_filter.window == 1
    assert filt._signal_filter.max_delta is None


# ── Set Name... dialog ────────────────────────────────────────────────────────────

def test_set_name_dialog_updates_name_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText",
        lambda *a, **kw: ("Reservoir Level", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_name_dialog()
    assert filt._name == "Reservoir Level"


def test_set_name_dialog_retitles_menu(filt, monkeypatch):
    from ppc.processors.filter import qt_data_filter
    menu = filt.get_menu()
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText",
        lambda *a, **kw: ("Reservoir Level", True))
    filt._open_name_dialog()
    assert menu.title() == "Reservoir Level (temperature)"


def test_set_name_dialog_cancel_keeps_name(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText",
        lambda *a, **kw: ("Reservoir Level", False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_name_dialog()
    assert filt._name == "Filter"


# ── Set Field.../Set Range... dialogs ────────────────────────────────────────────

def test_set_field_dialog_updates_field_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "r_lvl"


def test_set_field_dialog_falls_back_to_text_without_wiring(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getItem",
        MagicMock(side_effect=AssertionError("getItem must not be called without a Wiring")))
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "r_lvl"


def test_set_field_dialog_falls_back_to_text_when_wiring_has_no_fields_yet(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    wiring = MagicMock()
    wiring.get_available_connector_fields.return_value = []
    filt.set_wiring(wiring)
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("r_lvl", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "r_lvl"


def test_set_field_dialog_offers_selection_from_wiring(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    wiring = MagicMock()
    wiring.get_available_connector_fields.return_value = ["r_lvl", "t_act", "t_set"]
    filt.set_wiring(wiring)
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getItem",
        lambda *a, **kw: ("t_set", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "t_set"


def test_set_field_dialog_preselects_current_field_even_if_not_yet_seen(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    wiring = MagicMock()
    wiring.get_available_connector_fields.return_value = ["r_lvl", "t_set"]  # "temperature" absent
    filt.set_wiring(wiring)
    captured = {}

    def fake_get_item(parent, title, label, items, current, editable):
        captured["items"] = items
        captured["current"] = current
        return items[current], False

    monkeypatch.setattr(qt_data_filter.QInputDialog, "getItem", fake_get_item)
    filt._open_field_dialog()
    assert captured["items"][captured["current"]] == "temperature"
    assert set(captured["items"]) == {"temperature", "r_lvl", "t_set"}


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


def _answer_range(monkeypatch, *answers):
    from ppc.processors.filter import qt_data_filter
    values = iter(answers)
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: next(values))


def test_set_range_dialog_updates_bounds_and_emits_config_changed(filt, monkeypatch, qtbot):
    _answer_range(monkeypatch, ("5", True), ("95,5", True))  # comma accepted too
    with qtbot.waitSignal(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (5.0, 95.5)


def test_set_range_dialog_empty_means_unbounded(filt, monkeypatch, qtbot):
    _answer_range(monkeypatch, ("", True), ("  ", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (None, None)


def test_set_range_dialog_cancel_on_min_keeps_bounds(filt, monkeypatch, qtbot):
    _answer_range(monkeypatch, ("5", False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (0.0, 100.0)


def test_set_range_dialog_invalid_text_keeps_bounds(filt, monkeypatch, qtbot):
    _answer_range(monkeypatch, ("abc", True))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_range_dialog()
    assert (filt._min_val, filt._max_val) == (0.0, 100.0)


def test_set_range_dialog_refuses_min_above_max(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    _answer_range(monkeypatch, ("100", True), ("20", True))
    warned = []
    monkeypatch.setattr(qt_data_filter.QMessageBox, "warning", lambda *a, **kw: warned.append(a))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_range_dialog()
    assert warned
    assert (filt._min_val, filt._max_val) == (0.0, 100.0)


def test_set_window_dialog_updates_window_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getInt", lambda *a, **kw: (7, True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_window_dialog()
    assert filt._signal_filter.window == 7


def test_set_window_dialog_cancel_keeps_window(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getInt", lambda *a, **kw: (7, False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_window_dialog()
    assert filt._signal_filter.window == 1


def test_set_max_delta_dialog_updates_threshold_and_emits_config_changed(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("2.5", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_max_delta_dialog()
    assert filt._signal_filter.max_delta == pytest.approx(2.5)


def test_set_max_delta_dialog_empty_text_disables_outlier_rejection(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    filt._signal_filter.set_max_delta(5.0)
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_max_delta_dialog()
    assert filt._signal_filter.max_delta is None


def test_set_max_delta_dialog_cancel_keeps_threshold(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("2.5", False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_max_delta_dialog()
    assert filt._signal_filter.max_delta is None


def test_set_max_delta_dialog_invalid_text_keeps_threshold(filt, monkeypatch, qtbot):
    from ppc.processors.filter import qt_data_filter
    filt._signal_filter.set_max_delta(5.0)
    monkeypatch.setattr(qt_data_filter.QInputDialog, "getText", lambda *a, **kw: ("not-a-number", True))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_max_delta_dialog()
    assert filt._signal_filter.max_delta == pytest.approx(5.0)
