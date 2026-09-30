// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#ifndef INFLUX_BUILDER_H
#define INFLUX_BUILDER_H

#include <stdint.h>

// Builds InfluxDB Line Protocol payloads in a fixed buffer.
// Call write() for each field, then payload() to get the string.
// reset() is safe to call repeatedly — measurement prefix is preserved.
class InfluxBuilder {
public:
    InfluxBuilder(const char* measurement);

    void write(const char* field, float value);
    void write(const char* field, int32_t value);
    void write(const char* field, bool value);
    void write(const char* field, const char* value);

    const char* payload() const;
    void reset();

private:
    char _buf[512];
    char _measurement[64]; // kept so reset() can restore the prefix
    bool _first;
    void _append(const char* field);
};

#endif // INFLUX_BUILDER_H
