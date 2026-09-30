// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#ifndef ROTARY_DECODER_H
#define ROTARY_DECODER_H

#include <stdint.h>

enum RotaryDir { ROT_NONE, ROT_CW, ROT_CCW };

// Full-step quadrature decoder for KY-040-style encoders (Ben Buxton state-table
// method, public domain algorithm). Poll-based — call poll() once per loop() with
// the raw CLK/DT pin levels. Bounce on cheap encoders produces invalid state
// transitions that the table rejects on its own; no time-based debounce needed.
// Polled rather than interrupt-driven on purpose: the SAMD21 maps its GPIOs onto
// only 16 external interrupt lines, so CLK and DT could share one depending on pin
// choice. A hand-turned encoder is slow enough for loop() polling, which also fits
// the sketch's non-blocking MQTT loop.
class RotaryDecoder {
public:
    RotaryDir poll(bool clk, bool dt);

private:
    uint8_t _state = 0; // R_START
};

#endif // ROTARY_DECODER_H
