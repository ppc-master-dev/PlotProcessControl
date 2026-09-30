// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#include "InfluxParser.h"
#include <string.h>
#include <stdlib.h>

bool InfluxParser::parse(const char* payload) {
    _count = 0;
    _measurement[0] = '\0';

    if (!payload || strchr(payload, '=') == nullptr)
        return false;

    // strtok modifies the string in place — work on a local copy
    char buf[256];
    strncpy(buf, payload, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    // first space separates "measurement[,tags]" from "fields[ timestamp]"
    char* space = strchr(buf, ' ');
    if (!space) return false;
    *space = '\0';
    char* fields_str = space + 1;

    // strip optional nanosecond timestamp (second space)
    char* ts = strchr(fields_str, ' ');
    if (ts) *ts = '\0';

    // tags follow the measurement after a comma — drop them, not needed here
    char* tag_sep = strchr(buf, ',');
    if (tag_sep) *tag_sep = '\0';
    strncpy(_measurement, buf, sizeof(_measurement) - 1);
    _measurement[sizeof(_measurement) - 1] = '\0';

    char* token = strtok(fields_str, ",");
    while (token && _count < INFLUX_MAX_FIELDS) {
        char* eq = strchr(token, '=');
        if (!eq) { token = strtok(nullptr, ","); continue; }
        *eq = '\0';

        strncpy(_fields[_count].key, token,  INFLUX_KEY_LEN - 1);
        _fields[_count].key[INFLUX_KEY_LEN - 1] = '\0';
        strncpy(_fields[_count].raw, eq + 1, INFLUX_VAL_LEN - 1);
        _fields[_count].raw[INFLUX_VAL_LEN - 1] = '\0';

        _detectType(_fields[_count]);
        _count++;

        token = strtok(nullptr, ",");
    }

    return _count > 0;
}

void InfluxParser::_detectType(InfluxField& f) {
    const char* v = f.raw;
    size_t len = strlen(v);

    if (len == 0) { f.type = INFLUX_STRING; return; }

    // string: surrounded by quotes — strip both in place
    // memmove because src (raw+1) and dst (raw) overlap
    if (v[0] == '"') {
        f.type = INFLUX_STRING;
        if (len >= 2 && v[len - 1] == '"') f.raw[len - 1] = '\0';
        memmove(f.raw, f.raw + 1, len);
        return;
    }

    // bool: t / T / true / True / TRUE / f / F / false / False / FALSE
    if (strcmp(v,"true")==0  || strcmp(v,"True")==0  || strcmp(v,"TRUE")==0  ||
        strcmp(v,"t")==0     || strcmp(v,"T")==0) { f.type = INFLUX_BOOL; return; }
    if (strcmp(v,"false")==0 || strcmp(v,"False")==0 || strcmp(v,"FALSE")==0 ||
        strcmp(v,"f")==0     || strcmp(v,"F")==0) { f.type = INFLUX_BOOL; return; }

    // integer: ends with 'i'
    if (v[len - 1] == 'i') { f.type = INFLUX_INT; return; }

    f.type = INFLUX_FLOAT;
}

const InfluxField* InfluxParser::_find(const char* key) const {
    for (uint8_t i = 0; i < _count; i++) {
        if (strcmp(_fields[i].key, key) == 0) return &_fields[i];
    }
    return nullptr;
}

const char* InfluxParser::measurement() const {
    return _measurement;
}

float InfluxParser::getFloat(const char* key) const {
    const InfluxField* f = _find(key);
    if (!f) return 0.0f;
    return atof(f->raw);
}

int32_t InfluxParser::getInt(const char* key) const {
    const InfluxField* f = _find(key);
    if (!f) return 0;
    // atol stops parsing at the first non-digit — 'i' suffix is silently ignored
    return (int32_t)atol(f->raw);
}

bool InfluxParser::getBool(const char* key) const {
    const InfluxField* f = _find(key);
    if (!f) return false;
    return (f->raw[0] == 't' || f->raw[0] == 'T');
}

const char* InfluxParser::getString(const char* key) const {
    const InfluxField* f = _find(key);
    if (!f) return "";
    return f->raw;
}

bool InfluxParser::hasKey(const char* key) const {
    return _find(key) != nullptr;
}
