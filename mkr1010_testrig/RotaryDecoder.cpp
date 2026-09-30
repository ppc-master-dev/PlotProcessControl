// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#include "RotaryDecoder.h"

// State-table encoding after Ben Buxton's Rotary library (public domain).
namespace {
    constexpr uint8_t R_START     = 0x0;
    constexpr uint8_t R_CW_FINAL  = 0x1;
    constexpr uint8_t R_CW_BEGIN  = 0x2;
    constexpr uint8_t R_CW_NEXT   = 0x3;
    constexpr uint8_t R_CCW_BEGIN = 0x4;
    constexpr uint8_t R_CCW_FINAL = 0x5;
    constexpr uint8_t R_CCW_NEXT  = 0x6;

    constexpr uint8_t DIR_CW  = 0x10;
    constexpr uint8_t DIR_CCW = 0x20;

    const uint8_t TTABLE[7][4] = {
        {R_START,    R_CW_BEGIN,  R_CCW_BEGIN, R_START},
        {R_CW_NEXT,  R_START,     R_CW_FINAL,  R_START | DIR_CW},
        {R_CW_NEXT,  R_CW_BEGIN,  R_START,     R_START},
        {R_CW_NEXT,  R_CW_BEGIN,  R_CW_FINAL,  R_START},
        {R_CCW_NEXT, R_START,     R_CCW_BEGIN, R_START},
        {R_CCW_NEXT, R_CCW_FINAL, R_START,     R_START | DIR_CCW},
        {R_CCW_NEXT, R_CCW_FINAL, R_CCW_BEGIN, R_START},
    };
}

RotaryDir RotaryDecoder::poll(bool clk, bool dt) {
    uint8_t pinstate = (dt << 1) | clk;
    _state = TTABLE[_state & 0xF][pinstate];

    switch (_state & 0x30) {
        case DIR_CW:  return ROT_CW;
        case DIR_CCW: return ROT_CCW;
        default:      return ROT_NONE;
    }
}
