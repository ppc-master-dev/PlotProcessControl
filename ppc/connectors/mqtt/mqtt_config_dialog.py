# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Modal dialog for editing and confirming MQTT connection settings.

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QInputDialog, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout
)
from ppc.connectors.atomic.topic_scanner import TopicScanner, subscribe_candidates

SCAN_DURATION_MS = 5000  ##< Long enough to catch a device publishing every 2 s at least twice.


## @brief Modal dialog for editing MQTT connection settings.
## Returns validated values via get_settings() after exec() == Accepted.
class MqttConfigDialog(QDialog):

    ## @param broker        Initial broker address.
    ## @param port          Initial port (1–65535).
    ## @param topic         Initial subscribe topic (may contain MQTT wildcards).
    ## @param publish_topic Initial publish topic (concrete, no wildcards — see
    ## MqttController's own note on why this is separate from "topic").
    ## @param keep_alive    Initial keep-alive interval in seconds.
    ## @param scanner       Topic discovery backend behind "Scan..."; defaults to a real
    ## TopicScanner, injectable for tests.
    ## @param parent        Qt parent object.
    def __init__(self, broker: str, port: int, topic: str, publish_topic: str,
                 keep_alive: int, scanner: TopicScanner | None = None, parent=None):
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

        self._scanner = scanner or TopicScanner()
        self._scan_button = QPushButton(self.tr("Scan..."))
        self._scan_button.clicked.connect(self._start_scan)
        self._scan_timer = QTimer(self)
        self._scan_timer.setSingleShot(True)
        self._scan_timer.setInterval(SCAN_DURATION_MS)
        self._scan_timer.timeout.connect(self._finish_scan)

        topic_row = QHBoxLayout()
        topic_row.addWidget(self._topic)
        topic_row.addWidget(self._scan_button)

        form = QFormLayout()
        form.addRow(self.tr("Broker"), self._broker)
        form.addRow(self.tr("Port"), self._port)
        form.addRow(self.tr("Subscribe Topic"), topic_row)
        form.addRow(self.tr("Publish Topic"), self._publish_topic)
        form.addRow(self.tr("Keep Alive (s)"), self._keep_alive)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)




    ## @brief Listen on the broker/port currently entered — not the live connection's — for
    ## SCAN_DURATION_MS, then offer what was found. Non-blocking; the dialog stays responsive.
    def _start_scan(self):
        self._scan_button.setEnabled(False)
        self._scan_button.setText(self.tr("Scanning..."))
        self._scanner.start(self._broker.text(), self._port.value())
        self._scan_timer.start()


    ## @brief Stop the scan and let the user pick a subscribe filter from the topics seen.
    ## The pick is editable, and only lands in the Subscribe Topic field — a publish target
    ## must be concrete, and nothing seen on the wire says where a device listens.
    def _finish_scan(self):
        topics = self._scanner.stop()
        self._scan_button.setText(self.tr("Scan..."))
        self._scan_button.setEnabled(True)

        if not self._scanner.connected():
            QMessageBox.warning(self, self.tr("Topic Scan"),
                                self.tr("Could not connect to the broker."))
            return
        if not topics:
            QMessageBox.information(self, self.tr("Topic Scan"),
                                    self.tr("No messages received during the scan."))
            return

        choice, ok = QInputDialog.getItem(self, self.tr("Topic Scan"),
                                          self.tr("Subscribe Topic"),
                                          subscribe_candidates(topics), 0, True)
        if ok and choice:
            self._topic.setText(choice)


    ## @brief Stop a still-running scan when the dialog closes, whichever way it closes.
    def done(self, result: int):
        if self._scan_timer.isActive():
            self._scan_timer.stop()
            self._scanner.stop()
        super().done(result)




    ## @brief Return current dialog values as a dict compatible with MqttConnector.set_settings().
    def get_settings(self) -> dict:
        return {
            "broker":          self._broker.text(),
            "port":            self._port.value(),
            "topic":           self._topic.text(),
            "publish_topic":   self._publish_topic.text(),
            "keep_alive_time": self._keep_alive.value(),
        }
