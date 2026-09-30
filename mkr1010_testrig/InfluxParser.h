// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#ifndef INFLUX_PARSER_H
#define INFLUX_PARSER_H

#include <stdint.h>

#define INFLUX_MAX_FIELDS 8
#define INFLUX_KEY_LEN    32
#define INFLUX_VAL_LEN    64 // must hold quoted string values including surrounding quotes
#define INFLUX_MEAS_LEN   32

enum InfluxType { INFLUX_FLOAT, INFLUX_INT, INFLUX_BOOL, INFLUX_STRING };

struct InfluxField {
    char       key[INFLUX_KEY_LEN];
    char       raw[INFLUX_VAL_LEN]; // type suffixes and quotes stripped in-place by _detectType
    InfluxType type;
};

// Parses InfluxDB Line Protocol payloads into typed fields.
// Tags are silently ignored — only measurement name and field set are exposed.
// parse() operates on an internal copy; the original payload is not modified.
class InfluxParser {
public:
    bool        parse(const char* payload);

    const char* measurement() const;
    float       getFloat(const char* key)  const;
    int32_t     getInt(const char* key)    const;
    bool        getBool(const char* key)   const;
    const char* getString(const char* key) const;
    bool        hasKey(const char* key)    const;

private:
    char        _measurement[INFLUX_MEAS_LEN];
    InfluxField _fields[INFLUX_MAX_FIELDS];
    uint8_t     _count;

    const InfluxField* _find(const char* key) const;
    void               _detectType(InfluxField& f);
};

#endif // INFLUX_PARSER_H
