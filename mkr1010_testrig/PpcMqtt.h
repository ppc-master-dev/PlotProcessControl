// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#ifndef PPC_MQTT_H
#define PPC_MQTT_H

#include <ArduinoMqttClient.h>
#include <functional>
#include "InfluxBuilder.h"

// MQTT client with InfluxDB Line Protocol send support.
// Wraps ArduinoMqttClient; builds the publish topic as prefix + MAC + suffix on
// connect(), so multiple devices can share the same topic scheme without collision.
// Prefix and suffix are stored, not copied — pass string literals.
class PpcMqtt {
public:
    PpcMqtt(Client& network, const char* topic_prefix, const char* measurement,
            const char* topic_suffix = "");

    void setBroker(const char* broker, uint16_t port);
    bool connect(const char* clientId);
    void loop();
    bool connected();
    int  connectError();
    const char* macHex() const; // 12 hex digits, empty before the first connect()

    void write(const char* field, float value);
    void write(const char* field, int32_t value);
    void write(const char* field, bool value);
    void write(const char* field, const char* value);
    void send();

    bool subscribe(const char* topic);
    void setOnMessage(std::function<void(const char* topic, const char* payload)> cb);

private:
    MqttClient    _client;
    InfluxBuilder _builder;
    const char*   _prefix;
    const char*   _suffix;
    char          _macHex[13];
    char          _topic[64]; // prefix + MAC + suffix, rebuilt in connect()
    const char*   _broker;
    uint16_t      _port;

    std::function<void(const char*, const char*)> _onMessage;

    // ArduinoMqttClient::onMessage() only accepts a plain function pointer, not std::function.
    // _self bridges to the instance; assumes one PpcMqtt per sketch.
    static PpcMqtt* _self;
    static void     _msgHandler(int size);
    void            _handleMessage(int size);

    void _mac_to_hex(char* hex, byte* mac);
};

#endif // PPC_MQTT_H
