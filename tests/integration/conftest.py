import threading
import pytest
from tests.integration.mqtt_simulator import mqtt_simulator  # noqa: F401 — fixture re-export
from ppc.controllers.connections.mqtt import MqttController


@pytest.fixture
def mqtt_ctrl():
    connected = threading.Event()

    ctrl = MqttController()
    ctrl.set_status_callback(lambda _name, ok: connected.set() if ok else None)
    ctrl.start_connection()

    if not connected.wait(timeout=3.0):
        ctrl.stop_connection()
        pytest.skip("MqttController could not connect — integration test skipped")

    yield ctrl
    ctrl.stop_connection()
