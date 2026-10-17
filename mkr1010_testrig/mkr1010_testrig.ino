// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl
//
// Input/SetPoint test rig — validates the QtInputTemplate -> Connector.send()
// path against real hardware for the first time. Subscribes
// to the topic PPC's MqttConnector publishes setpoints to (set in PPC's MQTT config
// dialog, see README.txt) and shows the received t_set alongside a locally
// generated, encoder-adjustable t_act on the LCD — full round-trip visibility
// without needing to watch the PPC UI. Every accepted t_set is echoed back on the
// same topic t_act is published on, so PPC's Input widget shows the setpoint the
// device actually took over, not just the one it sent.
//
// Line Protocol handling lives in PpcMqtt / InfluxParser / InfluxBuilder — see
// README.txt in this folder.
//
// Hardware: MKR WiFi 1010, KY-040 rotary encoder, 2004A LCD via PCF8574T I2C
// backpack behind an I2C level shifter. See mkr1010_testrig_wiring.pdf for the full
// wiring plan.
//
// Power: lab PSU (5V) -> VIN, not the 5V pin. VIN runs through the onboard
// BQ24195LRGET-A charge-path IC, which combines cleanly with USB VBUS during
// flashing; the 5V pin has no such protection and would fight USB directly.
//
// Requires the "LiquidCrystal_I2C" library (Library Manager). Verify LCD_I2C_ADDR
// below with the included i2c_scanner sketch before relying on it — do not assume
// 0x27, it depends on this backpack's A0-A2 solder jumpers.

#include <WiFiNINA.h>
#include <utility/wifi_drv.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#include "arduino_secrets.h"
#include "PpcMqtt.h"
#include "InfluxParser.h"
#include "RotaryDecoder.h"

// --- Wire protocol — PPC must be configured to match, see README.txt ---------------
// Same topic scheme as the diyPresso One: the rig publishes on
// diyPressoOne/<MAC>/state and subscribes to diyPressoOne/<MAC>/set (MAC printed on
// Serial after connecting). A fresh PPC install has no publish topic and subscribes to
// diyPressoOne/#. For the rig, set PPC's publish topic to diyPressoOne/<MAC>/set and
// its subscribe topic to diyPressoOne/+/state. Subscribe and publish must stay
// disjoint: with PPC still on diyPressoOne/# it receives its own setpoint send back,
// and the Input widget shows a t_set "confirmed" by the broker loopback even with the
// rig unplugged.
#define MQTT_TOPIC_PREFIX "diyPressoOne/" // PpcMqtt inserts the MAC in connect()
#define MQTT_PUB_SUFFIX   "/state"
#define MQTT_SUB_SUFFIX   "/set"
#define MEASUREMENT  "machine"
#define CLIENT_ID    "mkr1010_testrig"

// --- Pins — see mkr1010_testrig_wiring.pdf -----------------------------------------
#define PIN_ENC_CLK 0
#define PIN_ENC_DT  1
#define PIN_ENC_SW  2
// SDA/SCL: fixed on this board to D11/D12 (Wire.begin() handles them internally).

// --- LCD ----------------------------------------------------------------------------
// 0x60 (ATECC508A-MAH crypto chip) and 0x6B (BQ24195LRGET-A charge-path IC) are
// onboard the MKR WiFi 1010 itself, sharing this same SDA/SCL bus — the LCD's
// address will never legitimately land on either.
#define LCD_I2C_ADDR 0x27 // confirmed with i2c_scanner (A0-A2 jumpers open)
#define LCD_COLS 20
#define LCD_ROWS 4
#define LCD_REFRESH_MS 200

#define CONNECT_RETRY_MS 5000

// --- RGB LED — driven by the NINA module, not a regular GPIO ----------------------
#define LED_PIN_GREEN  25
#define LED_BRIGHTNESS 20
#define BLINK_COUNT    3
#define BLINK_MS       150

// --- Simulated t_act — range/step mirror ppc/config.py's data_filter bounds --------
#define T_ACT_MIN         0.0f
#define T_ACT_MAX         130.0f
#define T_ACT_STEP        0.5f
#define T_ACT_DEFAULT     20.0f
#define PUBLISH_INTERVAL_MS 2000
#define SW_DEBOUNCE_MS      50

WiFiClient         wifiClient;
PpcMqtt            ppcMqtt(wifiClient, MQTT_TOPIC_PREFIX, MEASUREMENT, MQTT_PUB_SUFFIX);
InfluxParser       parser;
RotaryDecoder      encoder;
LiquidCrystal_I2C  lcd(LCD_I2C_ADDR, LCD_COLS, LCD_ROWS);

float    t_act          = T_ACT_DEFAULT;
float    t_set_last     = 0.0f;
bool     t_set_received = false;
bool     t_set_echo_pending = false;

uint32_t last_publish   = 0;
uint32_t last_lcd       = 0;
uint32_t sw_last_change = 0;
int      sw_last_state  = HIGH;

// Signals "sketch is running, hardware init done" before the potentially blocking
// connect phase.
void blinkReady() {
    WiFiDrv::pinMode(LED_PIN_GREEN, OUTPUT);
    for (int i = 0; i < BLINK_COUNT; i++) {
        WiFiDrv::analogWrite(LED_PIN_GREEN, LED_BRIGHTNESS);
        delay(BLINK_MS);
        WiFiDrv::analogWrite(LED_PIN_GREEN, 0);
        delay(BLINK_MS);
    }
}

void printRow(uint8_t row, const char* text) {
    char buf[LCD_COLS + 1];
    snprintf(buf, sizeof(buf), "%-20s", text);
    lcd.setCursor(0, row);
    lcd.print(buf);
}

// The connect loops block before loop() ever runs updateLcd(), so they report
// their own progress — otherwise the LCD stays blank while e.g. no broker answers.
// lastError keeps the previous attempt's failure on screen while the next one runs.
void showConnecting(const char* what, const char* target, unsigned attempt, const char* lastError) {
    char line[LCD_COLS + 1];
    snprintf(line, sizeof(line), "%s connecting", what);
    printRow(0, line);
    printRow(1, target);
    snprintf(line, sizeof(line), "Attempt %u", attempt);
    printRow(2, line);
    printRow(3, lastError);
}

// Short names so status, reason and signal fit one LCD row; indexed by wl_status_t.
const char* wifiStatusName(uint8_t status) {
    static const char* names[] = { "IDLE", "NOSSID", "SCAN", "OK", "FAIL", "LOST", "DISC" };
    return status < sizeof(names) / sizeof(names[0]) ? names[status] : "?";
}

// Signal strength of WIFI_SSID from a scan, or "not seen" — separates "out of
// reach" from "AP answers but refuses the login".
void describeSsid(char* out, size_t len) {
    // A STA still stuck in a failed connect refuses to scan (count -1).
    WiFi.disconnect();
    int count = WiFi.scanNetworks();
    for (int i = 0; i < count; i++) {
        if (strcmp(WiFi.SSID(i), WIFI_SSID) == 0) {
            snprintf(out, len, "%lddBm", (long)WiFi.RSSI(i));
            Serial.print("  seen on channel ");
            Serial.print(WiFi.channel(i));
            Serial.print(", ");
            Serial.print(out);
            Serial.print(", enc ");
            Serial.println(WiFi.encryptionType(i));
            return;
        }
    }
    snprintf(out, len, "not seen");
    Serial.print("  SSID not in scan, networks found: ");
    Serial.println(count);
}

// Every attempt starts from a clean disconnect and calls begin() again — a single
// begin() never recovers once the AP has rejected or dropped the handshake.
// Reason codes: see README.txt.
void connectWifi() {
    if (WiFi.status() == WL_NO_MODULE) {
        showConnecting("WiFi", "module not found", 0, "check NINA, restart");
        Serial.println("WiFi module not found");
        while (true) delay(1000);
    }
    Serial.print("NINA firmware ");
    Serial.println(WiFi.firmwareVersion());

    char lastError[LCD_COLS + 1] = "";
    for (unsigned attempt = 1; ; attempt++) {
        showConnecting("WiFi", WIFI_SSID, attempt, lastError);
        Serial.print("WiFi attempt ");
        Serial.println(attempt);
        WiFi.disconnect();
        uint8_t status = WiFi.begin(WIFI_SSID, WIFI_PASS);
        if (status == WL_CONNECTED) break;

        uint8_t reason = WiFi.reasonCode();
        Serial.print("  status ");
        Serial.print(wifiStatusName(status));
        Serial.print(", reason ");
        Serial.println(reason);
        char signal[12];
        describeSsid(signal, sizeof(signal));
        snprintf(lastError, sizeof(lastError), "%s r%u %s", wifiStatusName(status), reason, signal);
        showConnecting("WiFi", WIFI_SSID, attempt, lastError);
        delay(CONNECT_RETRY_MS);
    }
    Serial.print("WiFi OK, IP ");
    Serial.print(WiFi.localIP());
    Serial.print(", RSSI ");
    Serial.println(WiFi.RSSI());
}

void connectMqtt() {
    ppcMqtt.setBroker(BROKER, MQTT_PORT);
    char lastError[LCD_COLS + 1] = "";
    for (unsigned attempt = 1; ; attempt++) {
        showConnecting("MQTT", BROKER, attempt, lastError);
        Serial.print("MQTT attempt ");
        Serial.println(attempt);
        if (ppcMqtt.connect(CLIENT_ID)) break;

        snprintf(lastError, sizeof(lastError), "error %d", ppcMqtt.connectError());
        Serial.print("  ");
        Serial.println(lastError);
        delay(CONNECT_RETRY_MS);
    }
    Serial.println("MQTT OK");
    lcd.clear();
}

// Blocking is fine here: the rig has nothing that must keep running while offline.
void ensureConnected() {
    if (WiFi.status() != WL_CONNECTED) {
        connectWifi();
    }
    if (!ppcMqtt.connected()) {
        connectMqtt();
        char subTopic[64];
        snprintf(subTopic, sizeof(subTopic), "%s%s%s", MQTT_TOPIC_PREFIX, ppcMqtt.macHex(),
                 MQTT_SUB_SUFFIX);
        ppcMqtt.subscribe(subTopic);
        Serial.print("Subscribed to ");
        Serial.println(subTopic);
    }
}

void onMqttMessage(const char* topic, const char* payload) {
    if (!parser.parse(payload)) return;
    if (parser.hasKey("t_set")) {
        t_set_last = parser.getFloat("t_set");
        t_set_received = true;
        t_set_echo_pending = true;
        Serial.print("RX t_set: ");
        Serial.println(t_set_last);
    }
}

void pollEncoder() {
    RotaryDir dir = encoder.poll(digitalRead(PIN_ENC_CLK), digitalRead(PIN_ENC_DT));
    if (dir == ROT_NONE) return;

    t_act += (dir == ROT_CW) ? T_ACT_STEP : -T_ACT_STEP;
    t_act = constrain(t_act, T_ACT_MIN, T_ACT_MAX);
}

// SW is active-low (INPUT_PULLUP); press resets the simulated t_act to its default.
void pollButton() {
    int state = digitalRead(PIN_ENC_SW);
    if (state == sw_last_state) return;
    if (millis() - sw_last_change < SW_DEBOUNCE_MS) return;

    sw_last_change = millis();
    sw_last_state = state;
    if (state == LOW) {
        t_act = T_ACT_DEFAULT;
    }
}

void publishActual() {
    if (millis() - last_publish < PUBLISH_INTERVAL_MS) return;
    last_publish = millis();

    ppcMqtt.write("t_act", t_act);
    ppcMqtt.send();
}

// Deferred to loop() instead of publishing from onMqttMessage() — that callback
// runs inside ppcMqtt.loop()'s poll, and ArduinoMqttClient isn't safe to re-enter
// with a publish while it is still reading the incoming message.
void echoSetpoint() {
    if (!t_set_echo_pending) return;
    t_set_echo_pending = false;

    ppcMqtt.write("t_set", t_set_last);
    ppcMqtt.send();
}

// Neither dtostrf() nor snprintf's "%f" is reliably available across AVR/SAMD
// Arduino cores — dtostrf isn't declared on this core, and %f float support in
// vsnprintf isn't guaranteed either. Format manually via integer math instead.
void formatFloat(float val, char* out, size_t outlen) {
    bool neg = val < 0.0f;
    if (neg) val = -val;
    unsigned long scaled = (unsigned long)(val * 100.0f + 0.5f);
    unsigned long whole = scaled / 100;
    unsigned long frac = scaled % 100;
    char num[16];
    snprintf(num, sizeof(num), "%s%lu.%02lu", neg ? "-" : "", whole, frac);
    snprintf(out, outlen, "%6s", num);
}

void updateLcd() {
    if (millis() - last_lcd < LCD_REFRESH_MS) return;
    last_lcd = millis();

    char valbuf[8];
    char line[21];

    if (t_set_received) {
        formatFloat(t_set_last, valbuf, sizeof(valbuf));
        snprintf(line, sizeof(line), "SET(RX): %s", valbuf);
    } else {
        snprintf(line, sizeof(line), "SET(RX): ---");
    }
    printRow(0, line);

    formatFloat(t_act, valbuf, sizeof(valbuf));
    snprintf(line, sizeof(line), "ACT(TX): %s", valbuf);
    printRow(1, line);

    snprintf(line, sizeof(line), "WiFi:%-3s MQTT:%-3s",
             WiFi.status() == WL_CONNECTED ? "OK" : "--",
             ppcMqtt.connected() ? "OK" : "--");
    printRow(2, line);

    printRow(3, "Turn=Enc SW=Reset");
}

void setup() {
    Serial.begin(9600);

    pinMode(PIN_ENC_CLK, INPUT);
    pinMode(PIN_ENC_DT, INPUT);
    pinMode(PIN_ENC_SW, INPUT_PULLUP);

    Wire.begin();
    lcd.init();
    lcd.backlight();
    lcd.clear();

    blinkReady();
    ppcMqtt.setOnMessage(onMqttMessage);
    ensureConnected();
}

void loop() {
    ensureConnected();
    ppcMqtt.loop();
    pollEncoder();
    pollButton();
    echoSetpoint();
    publishActual();
    updateLcd();
}
