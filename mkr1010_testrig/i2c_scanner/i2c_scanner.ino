// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Sascha Schödl
//
// Standard I2C bus scanner. Run this once against the PCF8574T backpack before
// wiring it into mkr1010_testrig.ino — do not assume the common 0x27 default,
// the actual address depends on the backpack's A0-A2 solder jumpers.
// Update LCD_I2C_ADDR in mkr1010_testrig.ino with whatever address this reports.
//
// The MKR WiFi 1010 shares its SDA/SCL (D11/D12) with two onboard devices —
// expect these on every scan regardless of what's externally wired:
//   0x60 - ATECC508A-MAH crypto chip
//   0x6B - BQ24195LRGET-A charge-path IC
// Confirmed via forum.arduino.cc/t/i2c-addresses-on-mkr1010/1072586.

#include <Wire.h>

void setup() {
    Wire.begin();
    Serial.begin(9600);
    delay(200);
    Serial.println("I2C scanner starting...");
}

void loop() {
    int found = 0;

    for (uint8_t addr = 1; addr < 127; addr++) {
        Wire.beginTransmission(addr);
        uint8_t err = Wire.endTransmission();

        if (err == 0) {
            Serial.print("Device found at 0x");
            if (addr < 16) Serial.print("0");
            Serial.println(addr, HEX);
            found++;
        }
    }

    if (found == 0) Serial.println("No I2C devices found.");
    Serial.println("---");
    delay(3000);
}
