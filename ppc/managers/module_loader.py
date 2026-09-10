# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Discovers and instantiates modules via importlib Entry Points.

import logging
from importlib.metadata import entry_points

_log = logging.getLogger('ppc.module_loader')


## @brief Loads active modules from Entry Points.
## Qt-free. Callers pass active keys and optional constructor kwargs per key.
## Active keys are typically read from QSettings by the caller.
## @note Module-level logger, not self._log — every method here is a \@staticmethod, there is
## no instance to hold one.
class ModuleLoader:

    ## @brief List loadable entries for an Entry Point group.
    ## @return Dict of name -> class (not instances).
    @staticmethod
    def available(group: str) -> dict[str, type]:
        return {ep.name: ep.load() for ep in entry_points(group=group)}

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
                              "Entry Points, skipping", key, group)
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
                              "not registered via Entry Points, skipping", type_, key, group)
                continue
            kwargs = (type_config or {}).get(type_, {})
            instance = available[type_](**kwargs)
            instance._module_key  = key
            instance._module_type = type_
            result.append(instance)
        return result
