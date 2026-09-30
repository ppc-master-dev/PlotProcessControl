// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#include "InfluxBuilder.h"
#include <stdio.h>
#include <string.h>

InfluxBuilder::InfluxBuilder(const char* measurement) {
    strncpy(_measurement, measurement, sizeof(_measurement) - 1);
    _measurement[sizeof(_measurement) - 1] = '\0';
    reset();
}

void InfluxBuilder::_append(const char* field) {
    if (!_first)
        strncat(_buf, ",", sizeof(_buf) - strlen(_buf) - 1);
    strncat(_buf, field, sizeof(_buf) - strlen(_buf) - 1);
    strncat(_buf, "=",   sizeof(_buf) - strlen(_buf) - 1);
    _first = false;
}

void InfluxBuilder::write(const char* field, float value) {
    _append(field);
    char tmp[32];
    snprintf(tmp, sizeof(tmp), "%f", value);
    strncat(_buf, tmp, sizeof(_buf) - strlen(_buf) - 1);
}

void InfluxBuilder::write(const char* field, int32_t value) {
    _append(field);
    char tmp[16];
    snprintf(tmp, sizeof(tmp), "%ldi", (long)value); // 'i' suffix = InfluxDB integer type marker
    strncat(_buf, tmp, sizeof(_buf) - strlen(_buf) - 1);
}

void InfluxBuilder::write(const char* field, bool value) {
    _append(field);
    strncat(_buf, value ? "t" : "f", sizeof(_buf) - strlen(_buf) - 1);
}

void InfluxBuilder::write(const char* field, const char* value) {
    _append(field);
    strncat(_buf, "\"",  sizeof(_buf) - strlen(_buf) - 1);
    strncat(_buf, value, sizeof(_buf) - strlen(_buf) - 1);
    strncat(_buf, "\"",  sizeof(_buf) - strlen(_buf) - 1);
}

const char* InfluxBuilder::payload() const {
    return _buf;
}

void InfluxBuilder::reset() {
    // trailing space after measurement is required by InfluxDB Line Protocol
    snprintf(_buf, sizeof(_buf), "%s ", _measurement);
    _first = true;
}
