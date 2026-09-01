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
## @note Module-level logger, not self._log — every method here is a @staticmethod, there is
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
            result.append(available[key](**kwargs))
        return result
