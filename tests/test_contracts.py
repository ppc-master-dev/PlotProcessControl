# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl

from ppc.contracts import ContractDict, FieldSample, SetPoint, TextSample


# --- contract types themselves ---

def test_contract_types_are_distinct():
    assert ContractDict is not FieldSample
    assert FieldSample is not SetPoint
    assert ContractDict is not SetPoint
    assert TextSample not in (ContractDict, FieldSample, SetPoint)


# --- Connector subclasses (class-attribute access, no Qt instantiation required) ---

def test_mqtt_connector_contract():
    from ppc.connectors.mqtt.mqtt_connector import MqttConnector
    assert MqttConnector.output_type is ContractDict
    assert MqttConnector.input_type  is SetPoint


def test_serial_connector_contract():
    from ppc.connectors.serial.serial_connector import SerialConnector
    assert SerialConnector.output_type is ContractDict
    assert SerialConnector.input_type  is SetPoint


# --- Processor subclasses ---

def test_qt_data_filter_contract():
    from ppc.processors.filter.qt_data_filter import QtDataFilter
    assert QtDataFilter.input_type  is ContractDict
    assert QtDataFilter.output_type is FieldSample


def test_qt_text_filter_contract():
    from ppc.processors.filter.qt_text_filter import QtTextFilter
    assert QtTextFilter.input_type  is ContractDict
    assert QtTextFilter.output_type is TextSample


def test_qt_csv_writer_contract():
    from ppc.processors.csv_writer.qt_csv_writer import QtCsvWriter
    assert QtCsvWriter.input_type  is ContractDict
    assert QtCsvWriter.output_type is None


# --- UI widgets ---

def test_plot_template_contract():
    from ppc.ui.widgets.plot.plot_controller import QtPlotTemplate
    assert QtPlotTemplate.input_type  is FieldSample
    assert QtPlotTemplate.output_type is None


def test_input_template_contract():
    from ppc.ui.widgets.input.input_controller import QtInputTemplate
    assert QtInputTemplate.input_type  is FieldSample
    assert QtInputTemplate.output_type is SetPoint


# --- ABC base defaults ---

def test_connector_base_defaults():
    from ppc.connectors.abc.connector import Connector
    from ppc.contracts import ContractDict
    assert Connector.output_type is ContractDict
    assert Connector.input_type  is None


def test_processor_base_defaults():
    from ppc.processors.abc.processor import Processor
    assert Processor.input_type  is None
    assert Processor.output_type is None
