# WorkSafe Vision IoT Firmware

Arduino/PlatformIO firmware for ESP32 devices used in WorkSafe Vision hardware integration.

## 📁 Firmware Projects

### 1. `esp32_alert_controller/`
Hardware alert system controller.

**Features:**
- Receives MQTT commands from WorkSafe Vision
- Controls buzzer for audio alerts
- Controls RGB LEDs for visual status
- Supports flash patterns for critical alerts

**Hardware:**
- ESP32 Dev Board
- Active buzzer
- Red, Amber, Green LEDs (with resistors)

**MQTT Topics Subscribed:**
- `worksafe/actuators/buzzer`
- `worksafe/actuators/led`
- `worksafe/alerts`
- `worksafe/violations/#`

---

### 2. `esp32_environmental_sensors/`
Environmental monitoring station.

**Features:**
- Reads temperature/humidity (DHT22)
- Monitors air quality (MQ-135)
- Measures noise levels
- Publishes readings every 5 seconds

**Hardware:**
- ESP32 Dev Board
- DHT22 sensor
- MQ-135 gas sensor
- Sound level sensor

**MQTT Topics Published:**
- `worksafe/sensors/{zone}/data` (composite JSON)
- `worksafe/sensors/{zone}/temperature`
- `worksafe/sensors/{zone}/humidity`
- `worksafe/sensors/{zone}/air_quality`
- `worksafe/sensors/{zone}/noise`

---

## 🔧 Setup Instructions

### Prerequisites

1. **Arduino IDE** (v2.0+) or **PlatformIO**
   - Download: https://www.arduino.cc/en/software

2. **ESP32 Board Support**
   ```
   Arduino IDE → File → Preferences → Additional Board Manager URLs:
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   
   Tools → Board → Boards Manager → Search "ESP32" → Install
   ```

3. **Required Libraries** (Arduino IDE → Tools → Manage Libraries):
   - **PubSubClient** by Nick O'Leary
   - **DHT sensor library** by Adafruit (for sensors project)
   - **Adafruit Unified Sensor** (dependency)

---

## 🚀 Flashing Firmware

### Alert Controller

1. Open `esp32_alert_controller.ino` in Arduino IDE

2. Configure WiFi and MQTT:
   ```cpp
   const char* WIFI_SSID = "YourWiFiSSID";
   const char* WIFI_PASSWORD = "YourPassword";
   const char* MQTT_SERVER = "192.168.1.100";  // Your server IP
   ```

3. Select board and port:
   - Tools → Board → ESP32 Arduino → ESP32 Dev Module
   - Tools → Port → (select your ESP32's port)

4. Click Upload (→)

5. Open Serial Monitor (115200 baud) to verify connection

### Environmental Sensors

1. Open `esp32_environmental_sensors.ino`

2. Configure:
   ```cpp
   const char* WIFI_SSID = "YourWiFiSSID";
   const char* WIFI_PASSWORD = "YourPassword";
   const char* MQTT_SERVER = "192.168.1.100";
   const char* ZONE_ID = "zone_a";  // Change per deployment
   ```

3. Wire sensors:
   ```
   DHT22 Data    → GPIO 4
   MQ-135 Analog → GPIO 34
   Sound Analog  → GPIO 35
   ```

4. Upload and monitor serial output

---

## 🔌 Wiring Diagrams

### Alert Controller Wiring

```
ESP32 Pinout:
┌─────────────────────────────────┐
│                                 │
│  GPIO 5  ──────► Buzzer (+)     │
│  GPIO 18 ──────► Red LED (+)    │
│  GPIO 19 ──────► Amber LED (+)  │
│  GPIO 21 ──────► Green LED (+)  │
│  GND     ──────► All GND (-)    │
│                                 │
└─────────────────────────────────┘

LED Circuit (for each):
GPIO ──┬── 220Ω ──┬── LED (+) ──┬── GND
       │          │            │
```

### Sensor Station Wiring

```
ESP32 Pinout:
┌─────────────────────────────────────┐
│                                     │
│  GPIO 4  ──────► DHT22 Data         │
│  GPIO 34 ──────► MQ-135 Analog Out  │
│  GPIO 35 ──────► Sound Sensor Out   │
│                                     │
│  3.3V    ──────► Sensors VCC        │
│  GND     ──────► Sensors GND        │
│                                     │
└─────────────────────────────────────┘
```

---

## 🧪 Testing

### Test Alert Controller

1. Flash firmware and ensure WiFi/MQTT connected

2. Open terminal and test MQTT:
   ```bash
   # Test buzzer
   mosquitto_pub -h localhost -t "worksafe/actuators/buzzer" -m '{"action":"on"}'
   
   # Test red LED
   mosquitto_pub -h localhost -t "worksafe/actuators/led" -m '{"color":"red","mode":"solid"}'
   
   # Test critical alert
   mosquitto_pub -h localhost -t "worksafe/violations/critical" -m '{"severity":"critical"}'
   ```

3. Expected result:
   - Buzzer sounds for 3 seconds
   - Red LED lights up
   - Serial monitor shows received messages

### Test Sensor Station

1. Flash firmware

2. Subscribe to sensor data:
   ```bash
   mosquitto_sub -h localhost -t "worksafe/sensors/#" -v
   ```

3. Expected output (every 5 seconds):
   ```
   worksafe/sensors/zone_a/data {"temperature":25.3,"humidity":65.2,...}
   worksafe/sensors/zone_a/temperature 25.3
   worksafe/sensors/zone_a/humidity 65.2
   ```

---

## 🐛 Troubleshooting

### WiFi won't connect
- Verify SSID and password
- Ensure 2.4GHz WiFi (ESP32 doesn't support 5GHz)
- Check WiFi signal strength

### MQTT connection fails
- Verify MQTT broker IP address
- Ensure Mosquitto is running: `sudo systemctl status mosquitto`
- Check firewall allows port 1883

### Sensors return -999 or NaN
- Check sensor wiring (especially power and ground)
- Verify DHT22 data pin connection
- Allow 2 seconds after power-on for DHT to stabilize

### Buzzer doesn't sound
- Verify it's an **active buzzer** (has internal oscillator)
- Check polarity (+ to GPIO, - to GND)
- Test with `digitalWrite(BUZZER_PIN, HIGH)`

### LEDs don't light
- Check resistor values (220Ω recommended)
- Verify LED polarity (long leg = +)
- Test individual pins with `digitalWrite()`

---

## 📊 Serial Monitor Output Examples

### Alert Controller
```
=================================
WorkSafe Vision Alert Controller
=================================

🌐 Connecting to WiFi: YourWiFi
✅ WiFi connected!
   IP address: 192.168.1.105
🔌 Connecting to MQTT broker...connected!
✅ Subscribed to alert topics
✅ Setup complete

📨 Message on [worksafe/actuators/buzzer]: {"action":"on","duration":3}
🔊 Buzzer ON for 3000ms
🔇 Buzzer OFF
```

### Sensor Station
```
=======================================
WorkSafe Vision Environmental Monitor
Zone: zone_a
=======================================

🌐 Connecting to WiFi: YourWiFi
✅ WiFi connected!
   IP: 192.168.1.106
🔌 Connecting to MQTT broker...connected!
✅ Setup complete

📊 Sensor readings:
   Temperature: 25.3 °C
   Humidity: 62.5 %
   Air Quality: 120 AQI
   Noise Level: 65.2 dB
✅ Data published
```

---

## 🔄 OTA Updates (Optional)

For remote firmware updates without USB:

1. Add OTA library to firmware:
   ```cpp
   #include <ArduinoOTA.h>
   
   void setup() {
     // ...existing setup...
     ArduinoOTA.begin();
   }
   
   void loop() {
     ArduinoOTA.handle();
     // ...existing loop...
   }
   ```

2. Upload new firmware over WiFi:
   ```bash
   Tools → Port → Network Port (ESP32 at 192.168.1.xxx)
   ```

---

## 📚 Additional Resources

- [ESP32 Arduino Core Documentation](https://docs.espressif.com/projects/arduino-esp32/)
- [PubSubClient MQTT Library](https://pubsubclient.knolleary.net/)
- [DHT Sensor Library](https://github.com/adafruit/DHT-sensor-library)
- [MQTT Protocol Guide](https://mqtt.org/)

---

## 💡 Customization Tips

### Change alert patterns
Modify `mqttCallback()` in alert controller to customize:
- Flash frequencies
- Buzzer durations
- LED color combinations

### Add more sensors
In sensor station, add new sensor reading functions and publish to additional MQTT topics.

### Multi-zone deployment
Change `ZONE_ID` and `MQTT_CLIENT_ID` for each ESP32 to deploy multiple units.

---

**Firmware ready to flash!** 🚀
