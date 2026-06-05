# This Python file uses the following encoding: utf-8
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Sascha Schödl
## @file
## @brief Abstract base class for all processing modules.

## @brief Interface contract for all processing modules. Qt-free.
## Each processor must implement process(). Processors with output carry
## a filterOutput signal and are wired to stage 2 by ProcessingManager.
class Processor:

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if getattr(cls, 'process') is Processor.process:
            raise TypeError(f"{cls.__name__} must implement: process")

    def process(self, data) -> None: ...
