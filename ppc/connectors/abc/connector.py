# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all Qt-facing connectors.

## @defgroup connectors Connectors
## @brief How Connectors are built: Atomic → Pipeline → Connector, one stack per protocol.
##
## Each protocol's Qt-free stack (e.g. MqttController + InfluxParser + InfluxBuilder, composed
## by MqttPipeline) lives under `atomic/`. The Connector (MqttConnector, SerialConnector) wraps
## exactly one Pipeline and adds nothing protocol-specific of its own — it is a pure Qt boundary:
## Signal handoff from background threads, the config dialog, and QSettings persistence. The
## Connector ABC enforces open()/close()/open_config_dialog() via __init_subclass__,
## same mechanism as Processor (see @ref processing) — not abc.ABCMeta, since that metaclass
## conflicts with PySide6's QObject metaclass. Active Connectors are discovered via Entry
## Points ("ppc.connectors") and owned by ConnectorManager (see @ref managers).

from PySide6.QtCore import QCoreApplication, QObject, Signal, QSettings
from PySide6.QtWidgets import QLabel, QMenu
from PySide6.QtGui import QAction
from ppc.contracts import ContractDict


## @brief Interface contract for all connectors.
## Each connector must implement open(), close() and open_config_dialog().
## get_menu() and get_status_widget() are optional hooks for dynamic UI contribution.
## Subclasses declare their data contract via class attributes (see @ref contracts):
## @code
##   output_type = ContractDict   # produced via dataReady
##   input_type  = SetPoint       # consumed via send()
## @endcode
## @ingroup connectors
class Connector(QObject):

    dataReady     = Signal(dict)       ##< Emitted with parsed field dict on every valid incoming message.
    statusChanged = Signal(str, bool)  ##< (connector_name, connected)

    output_type = ContractDict       ##< All connectors produce ContractDict via dataReady.
    input_type  = None               ##< SetPoint if send() is implemented, else None.
    _send_tags: list | None = None   ##< Tags accepted by send(); None = accept all. Override in subclass.

    ## @note Enforces the interface contract at subclass-definition time, not at instantiation —
    ## same mechanism as Processor (see @ref processing). Not abc.ABCMeta: that metaclass
    ## conflicts with PySide6's QObject metaclass.
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for m in ('open', 'close', 'open_config_dialog'):
            if getattr(cls, m) is getattr(Connector, m):
                raise TypeError(f"{cls.__name__} must implement '{m}'")


    ## @param parent Qt parent object.
    ## @param name   Connector display name — used in the status label and, lowercased, as the
    ## default settings_group.
    def __init__(self, parent=None, *, name: str = "?"):
        super().__init__(parent)
        self._name          = name
        self._connected     = False
        self._act_connect: QAction | None    = None
        self._act_disconnect: QAction | None = None
        self._act_reconnect: QAction | None  = None
        self._status_label  = QLabel(f"{name} ○")
        self._status_label.setStyleSheet("color: red;")
        self.statusChanged.connect(self._update_status)




    # ── Connection ────────────────────────────────────────────────────────────

    ## @brief Open the connection. Must be overridden; the base implementation is an unreachable stub.
    def open(self) -> None: ...

    ## @brief Close the connection. Must be overridden; the base implementation is an unreachable stub.
    def close(self) -> None: ...




    # ── Configuration ─────────────────────────────────────────────────────────

    ## @brief Open the connector's configuration dialog.
    ## @return True if the user accepted the dialog. Must be overridden; the base implementation
    ## is an unreachable stub.
    def open_config_dialog(self, parent=None) -> bool: ...


    ## @brief Close and reopen the connection — the only way a settings change made via
    ## open_config_dialog() (e.g. a new MQTT subscribe topic) reaches an already open connection.
    def reconnect(self) -> None:
        self.close()
        self.open()




    # ── Sending ───────────────────────────────────────────────────────────────

    ## @brief Send a tag/value pair. No-op by default; override to add send capability.
    def send(self, tag: str, value: float) -> None: ...


    ## @brief Whether this connector accepts send() calls for the given tag.
    ## @note Encapsulates the routing decision instead of exposing _send_tags directly —
    ## ConnectorManager.send() asks this, it doesn't need to know how the answer is derived.
    def accepts_tag(self, tag: str) -> bool:
        return self._send_tags is None or tag in self._send_tags




    # ── Menu and status ───────────────────────────────────────────────────────

    ## @brief Return a QMenu with Connect, Disconnect, Reconnect and Configure actions.
    ## @note Connect/Disconnect enabled state is kept in sync with statusChanged (see
    ## _update_status()) — clicking "Connect" while already connected previously did nothing
    ## with no feedback that the click had no effect.
    ## @note ConnectorManager._refresh_menu() may call this again on *any* connector's live
    ## add/remove, not just once at startup — self._act_connect/
    ## _act_disconnect get reassigned to fresh QActions each call. Still correct: _update_status()
    ## always targets whichever actions the most recent get_menu() call created, and that's
    ## always the menu currently reachable from "PPC" (the old QMenu is dropped by
    ## ConnectorManager's own menu.clear() first). Same reasoning as QtDataFilter's get_menu().
    def get_menu(self) -> QMenu:
        menu = QMenu(self._name)
        # translate() with a fixed context, not self.tr(): PySide6 looks a translation up under
        # the runtime class name (e.g. "MqttConnector"), lupdate files it under "Connector".
        self._act_connect    = QAction(QCoreApplication.translate("Connector", "Connect"), menu)
        self._act_disconnect = QAction(QCoreApplication.translate("Connector", "Disconnect"), menu)
        self._act_reconnect  = QAction(QCoreApplication.translate("Connector", "Reconnect"), menu)
        act_configure  = QAction(QCoreApplication.translate("Connector", "Configure..."), menu)
        self._act_connect.setEnabled(not self._connected)
        self._act_disconnect.setEnabled(self._connected)
        self._act_reconnect.setEnabled(self._connected)
        self._act_connect.triggered.connect(self.open)
        self._act_disconnect.triggered.connect(self.close)
        self._act_reconnect.triggered.connect(self.reconnect)
        act_configure.triggered.connect(lambda: self.open_config_dialog())
        menu.addAction(self._act_connect)
        menu.addAction(self._act_disconnect)
        menu.addAction(self._act_reconnect)
        menu.addSeparator()
        menu.addAction(act_configure)
        return menu


    ## @brief Return the QLabel that reflects connection status.
    def get_status_widget(self) -> QLabel:
        return self._status_label


    ## @brief Slot on statusChanged — updates the status label's text/color and, if get_menu()
    ## was already called, the Connect/Disconnect/Reconnect actions' enabled state.
    def _update_status(self, name: str, connected: bool):
        self._connected = connected
        if connected:
            self._status_label.setText(f"{name} ●")
            self._status_label.setStyleSheet("color: green;")
        else:
            self._status_label.setText(f"{name} ○")
            self._status_label.setStyleSheet("color: red;")
        if self._act_connect is not None:
            self._act_connect.setEnabled(not connected)
        if self._act_disconnect is not None:
            self._act_disconnect.setEnabled(connected)
        if self._act_reconnect is not None:
            self._act_reconnect.setEnabled(connected)




    # ── Settings ──────────────────────────────────────────────────────────────

    ## @brief Group name this connector owns within QSettings. Defaults to the connector name,
    ## lowercased (e.g. "MQTT" → "mqtt"). Override if a different group name is required.
    @property
    def settings_group(self) -> str:
        return self._name.lower()


    ## @brief Read this connector's settings from its own QSettings group and apply them.
    ## No-op by default; override in subclasses that persist settings.
    def load_settings(self, s: QSettings) -> None: ...

    ## @brief Write this connector's current settings to its own QSettings group.
    ## No-op by default; override in subclasses that persist settings.
    def save_settings(self, s: QSettings) -> None: ...


    ## @brief Whether ConnectorManager should call open() right after load_settings().
    ## False by default; override for connectors where a persisted configuration implies
    ## the user wants to connect automatically on startup.
    def should_auto_connect(self, s: QSettings) -> bool:
        return False


    ## @brief Read a QSettings value as int, coercing whatever the backend actually returned
    ## (QSettings.value() is typed as object — an INI-backed store returns everything as str).
    @staticmethod
    def _settings_int(s: QSettings, key: str, default: int) -> int:
        return int(str(s.value(key, default)))
