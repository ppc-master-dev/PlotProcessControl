// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl

#include "PpcMqtt.h"
#include <WiFiNINA.h>
#include <string.h>

PpcMqtt* PpcMqtt::_self = nullptr;

PpcMqtt::PpcMqtt(Client& network, const char* topic_prefix, const char* measurement)
    : _client(network), _builder(measurement), _broker(nullptr), _port(1883) {
    strncpy(_topic, topic_prefix, sizeof(_topic) - 1);
    _topic[sizeof(_topic) - 1] = '\0';
    _prefixLen = strlen(_topic);
    if (_prefixLen > sizeof(_topic) - 13) // leave room for 12 hex digits + terminator
        _prefixLen = sizeof(_topic) - 13;
    _self = this;
    _client.onMessage(PpcMqtt::_msgHandler);
}

void PpcMqtt::setBroker(const char* broker, uint16_t port) {
    _broker = broker;
    _port = port;
}

bool PpcMqtt::connect(const char* clientId) {

    _client.setId(clientId);

    byte mac[6];
    WiFi.macAddress(mac);
    // Written at the prefix end, not appended — connect() runs again on every retry.
    _mac_to_hex(_topic + _prefixLen, mac);

    return _client.connect(_broker, _port) == 1;
}

void PpcMqtt::loop() {
    _client.poll();
}

bool PpcMqtt::connected() {
    return _client.connected() == 1;
}

int PpcMqtt::connectError() {
    return _client.connectError();
}

void PpcMqtt::write(const char* field, float value) {
    _builder.write(field, value);
}

void PpcMqtt::write(const char* field, int32_t value) {
    _builder.write(field, value);
}

void PpcMqtt::write(const char* field, bool value) {
    _builder.write(field, value);
}

void PpcMqtt::write(const char* field, const char* value) {
    _builder.write(field, value);
}

void PpcMqtt::send() {
    if (!connected())
        return;
    const char* message = _builder.payload();
    size_t size = strlen(message);
    _client.beginMessage(_topic, (unsigned long)size);
    _client.print(message);
    _client.endMessage();
    _builder.reset();
}

bool PpcMqtt::subscribe(const char* topic) {
    return _client.subscribe(topic);
}

void PpcMqtt::setOnMessage(std::function<void(const char*, const char*)> cb) {
    _onMessage = cb;
}

void PpcMqtt::_msgHandler(int size) {
    if (_self) _self->_handleMessage(size);
}

void PpcMqtt::_handleMessage(int size) {
    if (!_onMessage) return;

    String topic = _client.messageTopic();

    char payload[512];
    int i = 0;
    while (_client.available() && i < (int)sizeof(payload) - 1)
        payload[i++] = (char)_client.read();
    payload[i] = '\0';

    _onMessage(topic.c_str(), payload);
}

void PpcMqtt::_mac_to_hex(char* hex, byte* mac) {

    static const char *hexchar = "0123456789ABCDEF";
    // WiFiNINA's WiFi.macAddress() fills the bytes LSB first; reverse them
    // so the topic matches the MAC as shown by routers and network tools.
    for(int i=0; i<6; i++)
    {
        hex[2*i+0] = hexchar[ (mac[5-i] >> 4) ];
        hex[2*i+1] = hexchar[ (mac[5-i] & 15) ];
    }

    hex[12] = 0;
}
