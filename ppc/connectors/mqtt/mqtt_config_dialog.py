# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Modal dialog for editing and confirming MQTT connection settings.

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QSpinBox, QVBoxLayout
)


## @brief Modal dialog for editing MQTT connection settings.
## Returns validated values via get_settings() after exec() == Accepted.
class MqttConfigDialog(QDialog):

    ## @param broker        Initial broker address.
    ## @param port          Initial port (1–65535).
    ## @param topic         Initial subscribe topic (may contain MQTT wildcards).
    ## @param publish_topic Initial publish topic (concrete, no wildcards — see
    ## MqttController's own note on why this is separate from "topic", T122).
    ## @param keep_alive    Initial keep-alive interval in seconds.
    ## @param parent        Qt parent object.
    def __init__(self, broker: str, port: int, topic: str, publish_topic: str,
                 keep_alive: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("MQTT Configuration"))
        self.setMinimumWidth(320)

        self._broker = QLineEdit(broker)
        self._port = QSpinBox()
        self._port.setRange(1, 65535)
        self._port.setValue(port)
        self._topic = QLineEdit(topic)
        self._publish_topic = QLineEdit(publish_topic)
        self._keep_alive = QSpinBox()
        self._keep_alive.setRange(1, 3600)
        self._keep_alive.setValue(keep_alive)

        form = QFormLayout()
        form.addRow(self.tr("Broker"), self._broker)
        form.addRow(self.tr("Port"), self._port)
        form.addRow(self.tr("Subscribe Topic"), self._topic)
        form.addRow(self.tr("Publish Topic"), self._publish_topic)
        form.addRow(self.tr("Keep Alive (s)"), self._keep_alive)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)

    ## @brief Return current dialog values as a dict compatible with MqttConnector.set_settings().
    def get_settings(self) -> dict:
        return {
            "broker":          self._broker.text(),
            "port":            self._port.value(),
            "topic":           self._topic.text(),
            "publish_topic":   self._publish_topic.text(),
            "keep_alive_time": self._keep_alive.value(),
        }
