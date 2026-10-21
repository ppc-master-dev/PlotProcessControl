import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path
import pytest
from ppc.config import CONNECTOR_DEFAULTS
from ppc.platform.app_identity import app_settings
from ppc.connectors.atomic.mqtt import MqttController
from tests.integration.mqtt_simulator import MqttSimulator

_TEST_PORT  = 1884
_TEST_TOPIC = "espresso"


@pytest.fixture(scope="session")
def test_port():
    return _TEST_PORT


## The Windows installer puts mosquitto under %ProgramFiles% but not on PATH.
def _find_mosquitto() -> str | None:
    exe = shutil.which("mosquitto")
    if exe is not None:
        return exe
    program_files = os.environ.get("ProgramFiles")
    if program_files is not None:
        candidate = Path(program_files) / "mosquitto" / "mosquitto.exe"
        if candidate.is_file():
            return str(candidate)
    return None


@pytest.fixture(scope="session")
def mqtt_broker():
    exe = _find_mosquitto()
    if exe is None:
        pytest.skip("mosquitto not found — MQTT integration tests skipped")
    proc = subprocess.Popen(
        [exe, "-p", str(_TEST_PORT)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(20):
        try:
            s = socket.create_connection(("127.0.0.1", _TEST_PORT), timeout=0.1)
            s.close()
            break
        except OSError:
            time.sleep(0.05)
    else:
        proc.terminate()
        proc.wait()
        pytest.fail(f"mosquitto started but port {_TEST_PORT} never opened")
    yield
    proc.terminate()
    proc.wait()


@pytest.fixture
def mqtt_simulator(mqtt_broker):
    sim = MqttSimulator(broker="127.0.0.1", port=_TEST_PORT, topic=_TEST_TOPIC)
    sim.connect()
    yield sim
    sim.disconnect()


## @brief A controller that is connected and subscribed. The status callback fires right after
## subscribe() is sent, not after the broker's SUBACK — a test publishing at that point can beat
## the subscription and the message is dropped (seen on the Windows runner). The broker registers
## the subscription before it sends the SUBACK, so waiting for it closes that window.
@pytest.fixture
def mqtt_ctrl(mqtt_broker):
    connected  = threading.Event()
    subscribed = threading.Event()
    ctrl = MqttController()
    ctrl.set_settings(port=_TEST_PORT, topic=_TEST_TOPIC)
    ctrl.set_status_callback(lambda _name, ok: connected.set() if ok else None)
    ctrl._client.on_subscribe = lambda *_: subscribed.set()
    ctrl.start_connection()
    assert connected.wait(timeout=3.0), "MqttController could not connect to test broker"
    assert subscribed.wait(timeout=3.0), "Broker did not acknowledge the subscription"
    yield ctrl
    ctrl.stop_connection()


## @brief Wipe the (already test-isolated, see tests/conftest.py) QSettings store completely
## before each test, then pre-seed "modules/connectors" — the one key ModuleRegistry's
## check_first_run() gates on. Left empty, check_first_run() opens a real, modal
## ModuleSetupDialog and blocks on dialog.exec() waiting for interaction that never comes in a
## headless test run. Pre-seeding it simulates an install past its first-run module selection
## (what every test here actually wants), not a first run. A full-stack test touches every other
## domain's settings group too — clearing everything first is simpler and safer than enumerating
## each one by hand, and does not touch the developer's real
## ~/.config/PlotProcessControl/DiyPresso.conf (conftest.py already redirected QSettings'
## backing path to a throwaway directory for the whole test session).
@pytest.fixture
def clean_settings():
    s = app_settings()
    s.clear()
    s.setValue("modules/connectors", CONNECTOR_DEFAULTS)
    s.sync()
    yield s
    s.clear()
