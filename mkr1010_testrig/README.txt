mkr1010_testrig — Input/SetPoint Test Rig
=========================================

What this is
-------------
Validates the PPC send path (QtInputTemplate -> Connector.send()) against real
hardware for the first time, since DiyPressoOne's own setpoint wire format was
never confirmed by the machine's maintainer. This rig subscribes to the MQTT
topic PPC's MqttConnector publishes SetPoints to and displays the result on an
LCD — a working round trip here confirms the send path independently of the
actual machine.

Wire protocol (same topic scheme as the diyPresso One):
  rig subscribes: diyPressoOne/<MAC>/set
  rig publishes:  diyPressoOne/<MAC>/state
  <MAC> is the board's MAC as 12 hex digits, printed on Serial after
  connecting ("Subscribed to ...").
  t_set  = received from PPC (validates the send path), echoed back on the
           publish topic once accepted
  t_act  = published by this rig, encoder-adjustable (simulates a live sensor
           reading, lets PPC's own receive path — already confirmed working
           2026-06-02 — be exercised too, and gives the LCD both directions
           for round-trip visibility)

PPC setup (MQTT -> Configure...) — a fresh PPC install has no topics set, so it
neither receives nor sends anything:
  Publish Topic:   diyPressoOne/<MAC>/set
  Subscribe Topic: diyPressoOne/+/state
Both are required. The subscribe topic also receives a diyPresso One on the
same broker; the publish topic picks the device. Subscribing to
diyPressoOne/# instead would also match PPC's own publish topic — the broker
loops every setpoint straight back, and the Input widget shows it as confirmed
even with the rig unplugged.


Files
-----
  mkr1010_testrig.ino          Main sketch
  RotaryDecoder.h / .cpp       KY-040 quadrature decode (Ben Buxton full-step
                                state table, polled instead of interrupt-driven
                                — reasoning in RotaryDecoder.h)
  PpcMqtt.h / .cpp             WiFi/MQTT connection, send and receive
  InfluxParser.h / .cpp        Parses incoming Line Protocol into typed fields
  InfluxBuilder.h / .cpp       Builds outgoing Line Protocol payloads
  MODULES.txt                  API guide for the three modules above
  arduino_secrets.h.example    Template for arduino_secrets.h (WiFi/broker
                                credentials, gitignored — see below)
  LICENSE                       MIT, applies to all files above
  i2c_scanner/i2c_scanner.ino  Run this FIRST — separate sketch


Module limitations
------------------
  - PpcMqtt builds its publish topic as prefix + MAC + suffix
    (hence diyPressoOne/<MAC>/state above).
  Full API and remaining limitations: MODULES.txt


Before first upload
--------------------
1. Copy arduino_secrets.h.example to arduino_secrets.h and fill in
   WIFI_SSID, WIFI_PASS and BROKER (host name or IP of the MQTT broker PPC
   connects to), MQTT_PORT if not 1883. arduino_secrets.h is gitignored — the
   credentials stay local, only the empty template is versioned.
2. Install the "LiquidCrystal_I2C" library via Arduino IDE Library Manager.
3. Wire only the PCF8574T backpack + LCD (not the encoder yet), power up,
   run i2c_scanner/i2c_scanner.ino, note the reported address.
4. Update LCD_I2C_ADDR in mkr1010_testrig.ino if it isn't 0x27.
5. Wire the encoder (CLK->D0, DT->D1, SW->D2), upload mkr1010_testrig.ino.


Pin plan
--------
See mkr1010_testrig_wiring.pdf in this folder for the full wiring diagram,
power plan and fault checklist.


Controls
--------
  Turn encoder   adjusts the simulated t_act by +-0.5 per detent (0-130 range)
  Press SW       resets t_act to 20.0
  LCD row 0      t_set as received from PPC ("---" until the first message)
  LCD row 1      t_act as currently published
  LCD row 2      WiFi / MQTT connection status
  LCD row 3      Controls hint


Connecting
----------
WiFi and MQTT are retried every 5 s, at startup and whenever the connection
drops at runtime. While connecting, LCD row 3 shows why the previous attempt
failed; Serial (9600 baud) prints the same plus NINA firmware, channel and IP.

  WiFi row 3     <status> r<reason> <signal>, e.g. "FAIL r15 -71dBm"
    status       NOSSID = network not found, FAIL = login failed,
                 DISC/LOST = dropped, IDLE = no answer
    reason       last disconnect reason from the NINA module:
                   2  auth expired          15  4-way handshake timeout
                   8  left (normal)              (usually wrong password)
                 201  AP not found         202  auth failed
                 203  association failed   204  handshake timeout
    signal       RSSI of WIFI_SSID from a scan, "not seen" if absent
                 (2.4 GHz only; below about -80 dBm expect drops)
  MQTT row 3     "error <n>": -2 TCP refused/unreachable, -1 timeout,
                 1-5 broker refused (5 = not authorized)

The first WiFi attempt after every boot fails with "FAIL r202" and the second
one connects (lab network, NINA firmware 3.0.1). A 2 s delay or a scan before
the first begin() did not change it; the retry covers it. Not yet checked on
another network, so whether the cause is the NINA firmware or the access point
is open.
