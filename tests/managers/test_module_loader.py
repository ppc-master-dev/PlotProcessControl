# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleLoader.

import pytest
from unittest.mock import patch, MagicMock
from ppc.contracts import ContractDict, FieldSample, SetPoint
from ppc.managers.module_loader import ModuleLoader


def _ep(name: str, cls):
    ep = MagicMock()
    ep.name = name
    ep.load.return_value = cls
    return ep


# ── available() ─────────────────────────────────────────────────────────────────

def test_available_returns_name_to_class_dict():
    class FakeModule: pass
    with patch('ppc.managers.module_loader.entry_points',
               return_value=[_ep("fake", FakeModule)]):
        result = ModuleLoader.available("ppc.test")
    assert result == {"fake": FakeModule}


# ── contract check at the plugin boundary ──────────────────────────────────────

def _declaring(input_type, output_type):
    return type("Declared", (), {"input_type": input_type, "output_type": output_type})


@pytest.mark.parametrize("group, input_type, output_type", [
    ("ppc.connectors",  SetPoint,     ContractDict),
    ("ppc.connectors",  None,         ContractDict),
    ("ppc.processors",  ContractDict, FieldSample),
    ("ppc.processors",  ContractDict, None),
    ("ppc.ui_elements", FieldSample,  None),
    ("ppc.ui_elements", FieldSample,  SetPoint),
])
def test_available_keeps_class_matching_group_contract(group, input_type, output_type):
    cls = _declaring(input_type, output_type)
    with patch('ppc.managers.module_loader.entry_points', return_value=[_ep("ok", cls)]):
        assert ModuleLoader.available(group) == {"ok": cls}


@pytest.mark.parametrize("group, input_type, output_type", [
    ("ppc.connectors",  SetPoint,     FieldSample),   # wrong output
    ("ppc.processors",  FieldSample,  FieldSample),   # wrong input
    ("ppc.processors",  None,         FieldSample),   # input not declared
    ("ppc.ui_elements", ContractDict, None),          # wrong input
    ("ppc.ui_elements", FieldSample,  ContractDict),  # wrong output
])
def test_available_skips_class_violating_group_contract(group, input_type, output_type, caplog):
    cls = _declaring(input_type, output_type)
    with patch('ppc.managers.module_loader.entry_points', return_value=[_ep("bad", cls)]):
        assert ModuleLoader.available(group) == {}
    assert "'bad'" in caplog.text and "skipping" in caplog.text


def test_available_skips_class_without_any_declaration():
    class Undeclared: pass
    with patch('ppc.managers.module_loader.entry_points',
               return_value=[_ep("bare", Undeclared)]):
        assert ModuleLoader.available("ppc.processors") == {}


def test_instantiate_skips_class_violating_group_contract():
    cls = _declaring(FieldSample, None)
    with patch('ppc.managers.module_loader.entry_points', return_value=[_ep("bad", cls)]):
        assert ModuleLoader.instantiate("ppc.processors", ["bad"]) == []


def test_shipped_modules_pass_their_group_contract():
    # The real Entry Points from pyproject.toml — a shipped module failing its own
    # group's contract would silently vanish from the app.
    for group in ("ppc.connectors", "ppc.processors", "ppc.ui_elements"):
        from importlib.metadata import entry_points
        declared = {ep.name for ep in entry_points(group=group)}
        assert declared and set(ModuleLoader.available(group)) == declared, group


# ── instantiate() ───────────────────────────────────────────────────────────────

def test_instantiate_creates_instance_for_active_key():
    instances = []
    class FakeModule:
        def __init__(self, **kw): instances.append(self)

    with patch('ppc.managers.module_loader.entry_points',
               return_value=[_ep("fake", FakeModule)]):
        result = ModuleLoader.instantiate("ppc.test", ["fake"])

    assert len(result) == 1
    assert isinstance(result[0], FakeModule)


def test_instantiate_skips_unknown_key():
    with patch('ppc.managers.module_loader.entry_points', return_value=[]):
        result = ModuleLoader.instantiate("ppc.test", ["nonexistent"])
    assert result == []


def test_instantiate_passes_config_kwargs():
    received = {}
    class FakeModule:
        def __init__(self, **kw): received.update(kw)

    with patch('ppc.managers.module_loader.entry_points',
               return_value=[_ep("fake", FakeModule)]):
        ModuleLoader.instantiate("ppc.test", ["fake"], {"fake": {"x": 42}})

    assert received == {"x": 42}
