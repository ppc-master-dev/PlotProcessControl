# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Modal dialog for editing and confirming serial port settings.

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QComboBox, QPushButton,
    QHBoxLayout, QVBoxLayout
)
import serial.tools.list_ports


## @brief Modal dialog for editing serial connection settings.
## Returns validated values via get_settings() after exec() == Accepted.
class SerialConfigDialog(QDialog):

    ## @param port     Initially selected port (e.g. "/dev/ttyACM0").
    ## @param baudrate Initially selected baudrate.
    ## @param parent   Qt parent widget.
    def __init__(self, port: str, baudrate: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("Serial Configuration"))
        self.setMinimumWidth(320)

        self._port_combo = QComboBox()
        self._baudrate_combo = QComboBox()

        for rate in [9600, 19200, 38400, 57600, 115200]:
            self._baudrate_combo.addItem(str(rate), rate)
        index = self._baudrate_combo.findData(baudrate)
        if index >= 0:
            self._baudrate_combo.setCurrentIndex(index)

        refresh_btn = QPushButton(self.tr("Refresh"))
        refresh_btn.clicked.connect(self._scan_ports)

        port_row = QHBoxLayout()
        port_row.addWidget(self._port_combo, stretch=1)
        port_row.addWidget(refresh_btn)

        self._scan_ports()
        index = self._port_combo.findText(port)
        if index >= 0:
            self._port_combo.setCurrentIndex(index)

        form = QFormLayout()
        form.addRow(self.tr("Port"), port_row)
        form.addRow(self.tr("Baudrate"), self._baudrate_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)


    ## @brief Repopulate the port dropdown; preserves the current selection across rescans
    ## if it's still present.
    def _scan_ports(self):
        current = self._port_combo.currentText()
        self._port_combo.clear()
        for info in sorted(serial.tools.list_ports.comports()):
            self._port_combo.addItem(info.device)
        index = self._port_combo.findText(current)
        if index >= 0:
            self._port_combo.setCurrentIndex(index)


    ## @brief Return current dialog values as a dict compatible with SerialConnector.set_settings().
    def get_settings(self) -> dict:
        return {
            "port":     self._port_combo.currentText(),
            "baudrate": self._baudrate_combo.currentData(),
        }
