# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Discovers and instantiates modules via importlib Entry Points.

import logging
from importlib.metadata import entry_points

from ppc.contracts import ContractDict, FieldSample, SetPoint, TextSample

_log = logging.getLogger('ppc.module_loader')

## @brief Data contract each Entry Point group's classes must declare, as
## (allowed input_type values, allowed output_type values) — see @ref contracts.
## The managers wire by group, not by declared type: every "ppc.processors" class gets
## process(ContractDict), whatever it declares. Checking the declaration here, at the plugin
## boundary, keeps a class whose declared contract doesn't match that wiring from loading at all.
## Groups not listed here are not checked.
_GROUP_CONTRACTS: dict[str, tuple[tuple, tuple]] = {
    'ppc.connectors':  ((SetPoint, None),    (ContractDict,)),
    'ppc.processors':  ((ContractDict,),     (FieldSample, TextSample, None)),
    'ppc.ui_elements': ((FieldSample, None), (SetPoint, None)),
}


## @brief Readable name of a contract type (or None) for log messages.
def _type_name(t) -> str:
    return getattr(t, '__name__', repr(t))


## @brief Loads active modules from Entry Points.
## Qt-free. Callers pass active keys and optional constructor kwargs per key.
## Active keys are typically read from QSettings by the caller.
## @note Module-level logger, not self._log — every method here is a \@staticmethod, there is
## no instance to hold one.
class ModuleLoader:

    ## @brief List loadable entries for an Entry Point group.
    ## @return Dict of name -> class (not instances).
    ## @note Classes whose declared input_type/output_type don't match the group's contract
    ## (_GROUP_CONTRACTS) are logged and left out — the single gate for everything built on
    ## top: instantiation, the module setup dialog and first-run defaults.
    @staticmethod
    def available(group: str) -> dict[str, type]:
        result = {}
        for ep in entry_points(group=group):
            cls = ep.load()
            if ModuleLoader._matches_contract(group, ep.name, cls):
                result[ep.name] = cls
        return result

    ## @brief Check one class's declared contract against its group's expected contract.
    ## @note getattr with a default on purpose: an Entry Point can name any class, so the
    ## attributes can't be assumed to exist — a missing declaration reads as None.
    @staticmethod
    def _matches_contract(group: str, name: str, cls: type) -> bool:
        contract = _GROUP_CONTRACTS.get(group)
        if contract is None:
            return True
        inputs, outputs = contract
        input_type  = getattr(cls, 'input_type', None)
        output_type = getattr(cls, 'output_type', None)
        if input_type in inputs and output_type in outputs:
            return True
        _log.warning("module '%s' in group '%s' declares input_type=%s, output_type=%s — group "
                     "expects input_type in (%s), output_type in (%s); skipping",
                     name, group, _type_name(input_type), _type_name(output_type),
                     ", ".join(map(_type_name, inputs)), ", ".join(map(_type_name, outputs)))
        return False

    ## @brief Instantiate the given active keys, passing each key's config dict as kwargs.
    ## @note Keys not found in available(group) are logged and skipped, not raised as an error —
    ## a stale QSettings entry (e.g. a module renamed or removed since it was persisted) must
    ## not block loading of the other active modules.
    ## @note Tags each instance with its own Entry Point key as `_module_key` — the one stable
    ## identity available for a module whose configured state (e.g. QtDataFilter's field) can
    ## itself change at runtime. Deriving a settings group from mutable state would break on
    ## rename (the group name would move with it); the key never changes.
    @staticmethod
    def instantiate(group: str, active: list[str], config: dict | None = None) -> list:
        available = ModuleLoader.available(group)
        result = []
        for key in active:
            if key not in available:
                _log.warning("unknown module key '%s' in group '%s' — not registered via "
                              "Entry Points or rejected by its contract, skipping", key, group)
                continue
            kwargs = (config or {}).get(key, {})
            instance = available[key](**kwargs)
            instance._module_key = key
            result.append(instance)
        return result

    ## @brief Instantiate a list of {"key": instance_id, "type": entry_point_key} entries —
    ## the T089 multi-instance form: several instances can share one type (e.g. two
    ## QtDataFilter instances filtering different fields), each with its own key.
    ## @param group      Entry Point group name (e.g. "ppc.processors").
    ## @param instances  Each entry's "type" is looked up in available(group) for the class;
    ## "key" becomes the instance's `_module_key` (settings identity, stable across whatever
    ## the instance's own configurable state is).
    ## @param type_config Bootstrap kwargs keyed by type (not by instance key) — every new
    ## instance of a type starts from the same generic construction values; per-instance
    ## divergence (e.g. one filter's field vs. another's) is expected to arrive via each
    ## instance's own load_settings(), not from this bootstrap config.
    @staticmethod
    def instantiate_instances(group: str, instances: list[dict[str, str]],
                               type_config: dict | None = None) -> list:
        available = ModuleLoader.available(group)
        result = []
        for inst in instances:
            key, type_ = inst["key"], inst["type"]
            if type_ not in available:
                _log.warning("unknown module type '%s' (instance '%s') in group '%s' — "
                              "not registered via Entry Points or rejected by its contract, "
                              "skipping", type_, key, group)
                continue
            kwargs = (type_config or {}).get(type_, {})
            instance = available[type_](**kwargs)
            instance._module_key  = key
            instance._module_type = type_
            result.append(instance)
        return result
