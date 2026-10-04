import pytest
from ppc.processors.filter import qt_text_filter
from ppc.processors.filter.qt_text_filter import QtTextFilter
from ppc.platform.app_identity import app_settings


@pytest.fixture
def filt(qtbot):
    return QtTextFilter("boil", max_len=10)


# ── Signal emitted ─────────────────────────────────────────────────────────────

def test_string_value_emits_signal(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"boil": "HEATING", "time": 1000.0})
    assert sig.args == ["boil", pytest.approx(1000.0), "HEATING"]


## @note Empty means "no error" on devices that report it that way — dropping it would
## leave the last error frozen on display.
def test_empty_string_passes(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"boil": "", "time": 1.0})
    assert sig.args[2] == ""


def test_long_string_is_truncated_and_marked(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"boil": "OUT_OF_RANGE_SENSOR", "time": 1.0})
    assert sig.args[2] == "OUT_OF_RA…"
    assert len(sig.args[2]) == 10


def test_string_of_exactly_max_len_is_not_truncated(qtbot, filt):
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"boil": "0123456789", "time": 1.0})
    assert sig.args[2] == "0123456789"


# ── Signal suppressed ──────────────────────────────────────────────────────────

def test_missing_field_no_signal_and_no_warning(qtbot, filt, caplog):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"t_act": 93.1, "time": 1.0})
    assert not caplog.records


def test_missing_time_no_signal_but_warns(qtbot, filt, caplog):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"boil": "HEATING"})
    assert "time" in caplog.text


## @note bool included — isinstance(True, str) is false, but it is worth pinning since bool
## slips through the numeric Filter as int.
@pytest.mark.parametrize("value", [93.1, 1, True])
def test_non_string_no_signal_but_warns(qtbot, filt, caplog, value):
    with qtbot.assertNotEmitted(filt.filterOutput):
        filt.process({"boil": value, "time": 1.0})
    assert "non-string" in caplog.text


# ── Menu ───────────────────────────────────────────────────────────────────────

def test_menu_has_configure_actions(filt):
    titles = [a.text() for a in filt.get_menu().actions() if not a.isSeparator()]
    assert titles == ["Set Field...", "Set Name...", "Set Max Length..."]


def test_set_field_dialog_updates_field_retitles_menu_and_emits(filt, monkeypatch, qtbot):
    menu = filt.get_menu()
    monkeypatch.setattr(qt_text_filter.QInputDialog, "getText", lambda *a, **kw: ("brew", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "brew"
    assert menu.title() == "Text Filter (brew)"


def test_set_field_dialog_offers_selection_from_wiring(filt, monkeypatch, qtbot):
    class FakeWiring:
        def get_available_connector_fields(self):
            return ["boil", "brew"]
    filt.set_wiring(FakeWiring())
    monkeypatch.setattr(qt_text_filter.QInputDialog, "getItem", lambda *a, **kw: ("brew", True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_field_dialog()
    assert filt.get_field() == "brew"


def test_set_name_dialog_retitles_menu(filt, monkeypatch):
    menu = filt.get_menu()
    monkeypatch.setattr(qt_text_filter.QInputDialog, "getText", lambda *a, **kw: ("Boiler", True))
    filt._open_name_dialog()
    assert menu.title() == "Boiler (boil)"


def test_set_max_len_dialog_changes_truncation(filt, monkeypatch, qtbot):
    monkeypatch.setattr(qt_text_filter.QInputDialog, "getInt", lambda *a, **kw: (4, True))
    with qtbot.waitSignal(filt.configChanged):
        filt._open_max_len_dialog()
    with qtbot.waitSignal(filt.filterOutput) as sig:
        filt.process({"boil": "HEATING", "time": 1.0})
    assert sig.args[2] == "HEA…"


def test_set_max_len_dialog_cancel_keeps_length(filt, monkeypatch, qtbot):
    monkeypatch.setattr(qt_text_filter.QInputDialog, "getInt", lambda *a, **kw: (4, False))
    with qtbot.assertNotEmitted(filt.configChanged):
        filt._open_max_len_dialog()
    assert filt._max_len == 10


# ── settings ───────────────────────────────────────────────────────────────────

def test_settings_group_falls_back_to_field_without_module_key(filt):
    assert filt.settings_group == "text_filter_boil"


def test_save_then_load_settings_roundtrip(filt):
    filt._module_key = "text_filter_test"
    filt._name, filt._field, filt._max_len = "Brew State", "brew", 25
    s = app_settings()
    filt.save_settings(s)

    other = QtTextFilter("placeholder")
    other._module_key = "text_filter_test"
    other.load_settings(s)

    assert (other._name, other._field, other._max_len) == ("Brew State", "brew", 25)
    s.remove("text_filter_test")
