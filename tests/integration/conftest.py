import socket
import subprocess
import threading
import time
import pytest
from ppc.controllers.connections.mqtt import MqttController
from tests.integration.mqtt_simulator import MqttSimulator

_TEST_PORT  = 1884
_TEST_TOPIC = "espresso"


@pytest.fixture(scope="session")
def test_port():
    return _TEST_PORT


@pytest.fixture(scope="session")
def mqtt_broker():
    proc = subprocess.Popen(
        ["mosquitto", "-p", str(_TEST_PORT)],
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
    yield
    proc.terminate()
    proc.wait()


@pytest.fixture
def mqtt_simulator(mqtt_broker):
    sim = MqttSimulator(broker="127.0.0.1", port=_TEST_PORT, topic=_TEST_TOPIC)
    sim.connect()
    yield sim
    sim.disconnect()


@pytest.fixture
def mqtt_ctrl(mqtt_broker):
    connected = threading.Event()
    ctrl = MqttController()
    ctrl.set_settings(port=_TEST_PORT, topic=_TEST_TOPIC)
    ctrl.set_status_callback(lambda _name, ok: connected.set() if ok else None)
    ctrl.start_connection()
    assert connected.wait(timeout=3.0), "MqttController could not connect to test broker"
    yield ctrl
    ctrl.stop_connection()
