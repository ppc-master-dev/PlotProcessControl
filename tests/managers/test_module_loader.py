# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Unit tests for ModuleLoader.

from unittest.mock import patch, MagicMock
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
