

# 🔌 WorkSafe Vision IoT Integration Module

Hardware/IoT integration for WorkSafe Vision safety monitoring system.

## 📦 Components

### 1. **MQTT Bridge** (`mqtt_bridge.py`)
Central communication hub for all IoT devices.

**Features:**
- Publish/subscribe MQTT messaging
- Device discovery and management
- Topic-based routing
- Auto-reconnection

**Usage:**
```python
from Worksafe-vision.iot import get_mqtt_bridge

mqtt = get_mqtt_bridge(broker='192.168.1.100')
mqtt.publish_violation('critical', 'worker_123', ['no_hardhat'])
```

### 2. **Alert System** (`alert_system.py`)
Physical alert devices (buzzers, LEDs, speakers).

**Features:**
- Severity-based alert escalation
- Alert debouncing (prevent spam)
- Zone-specific targeting
- Voice announcements

**Usage:**
```python
from Worksafe-vision.iot import AlertSystem

alerts = AlertSystem(mqtt_broker='localhost')
alerts.trigger_alert('critical', 'worker_123', ['no_hardhat', 'no_vest'])
```

### 3. **Gate Controller** (`gate_controller.py`)
Smart entry/exit gate management.

**Features:**
- PPE-based access control
- Entry logging & audit trail
- Manual override for emergencies
- Multi-zone support

**Usage:**
```python
from Worksafe-vision.iot import GateController

gate = GateController(zone='main_entrance')
allowed = gate.check_and_control(detection_result)
```

### 4. **Environmental Monitor** (`environmental_monitor.py`)
Environmental sensor data collection.

**Features:**
- Temperature/humidity monitoring
- Air quality (gas/particulates)
- Noise level tracking
- Hazard threshold alerts

**Usage:**
```python
from Worksafe-vision.iot import EnvironmentalMonitor

env = EnvironmentalMonitor()
conditions = env.get_current_conditions(zone='zone_a')
```

---

## 🛠️ Hardware Requirements

### Minimum Setup
- **MQTT Broker**: Mosquitto (on main server)
- **ESP32 Dev Board**: $10-15 (for buzzers/LEDs)
- **Relay Module**: 5V relay for gate control
- **Buzzers & LEDs**: Piezo buzzer + RGB LEDs

### Recommended Setup
- **Raspberry Pi 4**: Entry gate with camera
- **NVIDIA Jetson Nano**: Edge processing ($100-150)
- **ESP32 Boards**: Multiple zones ($10 each)
- **DHT22 Sensors**: Temperature/humidity ($5)
- **MQ-135 Sensors**: Air quality ($8)
- **Sound Sensor**: Noise level monitoring ($5)

### Advanced Setup
- **NVIDIA Jetson Xavier**: Multi-camera zones ($400)
- **PoE IP Cameras**: Network cameras with power
- **Smart Helmets**: GPS + heart rate sensors
- **Display Boards**: 32" screens for dashboards

---

## 📡 Quick Start

### 1. Install MQTT Dependencies
```bash
pip install paho-mqtt
```

### 2. Setup MQTT Broker (Mosquitto)

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install mosquitto mosquitto-clients
sudo systemctl enable mosquitto
sudo systemctl start mosquitto
```

**Windows:**
Download from: https://mosquitto.org/download/

**macOS:**
```bash
brew install mosquitto
brew services start mosquitto
```

### 3. Test MQTT Connection
```bash
# Terminal 1: Subscribe
mosquitto_sub -h localhost -t "worksafe/#" -v

# Terminal 2: Publish
mosquitto_pub -h localhost -t "worksafe/test" -m "Hello"
```

### 4. Enable IoT in WorkSafe Vision

Edit `Worksafe-vision/app.py`:

```python
from Worksafe-vision.iot import AlertSystem, EnvironmentalMonitor

# Initialize IoT systems
alert_system = AlertSystem(mqtt_broker='localhost')
env_monitor = EnvironmentalMonitor(mqtt_broker='localhost')

# In your detection route:
@app.route('/api/detect', methods=['POST'])
def detect():
    # ... existing detection code ...
    
    # Check for violations
    for worker in results['workers']:
        if worker['severity'] == 'critical':
            alert_system.trigger_alert(
                severity='critical',
                worker_id=worker['id'],
                violations=worker['violations']
            )
    
    return jsonify(results)
```

---

## 🔧 Hardware Integration Examples

### Example 1: ESP32 Buzzer/LED Controller

**ESP32 Code** (Arduino IDE):
```cpp
#include <WiFi.h>
#include <PubSubClient.h>

#define BUZZER_PIN 5
#define RED_LED 18
#define AMBER_LED 19
#define GREEN_LED 21

WiFiClient espClient;
PubSubClient client(espClient);

void setup() {
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(AMBER_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  
  WiFi.begin("YourWiFi", "password");
  client.setServer("192.168.1.100", 1883);
  client.setCallback(callback);
}

void callback(char* topic, byte* payload, unsigned int length) {
  String msg = "";
  for (int i = 0; i < length; i++) {
    msg += (char)payload[i];
  }
  
  // Buzzer control
  if (String(topic) == "worksafe/actuators/buzzer") {
    digitalWrite(BUZZER_PIN, HIGH);
    delay(3000);
    digitalWrite(BUZZER_PIN, LOW);
  }
  
  // LED control
  if (String(topic) == "worksafe/actuators/led") {
    if (msg.indexOf("red") >= 0) {
      digitalWrite(RED_LED, HIGH);
      digitalWrite(AMBER_LED, LOW);
      digitalWrite(GREEN_LED, LOW);
    }
    else if (msg.indexOf("amber") >= 0) {
      digitalWrite(AMBER_LED, HIGH);
      digitalWrite(RED_LED, LOW);
      digitalWrite(GREEN_LED, LOW);
    }
    else if (msg.indexOf("green") >= 0) {
      digitalWrite(GREEN_LED, HIGH);
      digitalWrite(RED_LED, LOW);
      digitalWrite(AMBER_LED, LOW);
    }
  }
}

void loop() {
  if (!client.connected()) {
    reconnect();
  }
  client.loop();
}
```

### Example 2: Raspberry Pi Gate Controller

```python
# raspberry_pi_gate.py
import RPi.GPIO as GPIO
import cv2
import requests
from time import sleep

RELAY_PIN = 17
RED_LED = 22
GREEN_LED = 27

GPIO.setmode(GPIO.BCM)
GPIO.setup(RELAY_PIN, GPIO.OUT)
GPIO.setup(RED_LED, GPIO.OUT)
GPIO.setup(GREEN_LED, GPIO.OUT)

camera = cv2.VideoCapture(0)

def check_ppe():
    ret, frame = camera.read()
    _, buffer = cv2.imencode('.jpg', frame)
    
    response = requests.post(
        'http://worksafe-server:5000/api/detect',
        files={'image': buffer.tobytes()}
    )
    
    result = response.json()
    violations = result.get('violations', [])
    
    return len(violations) == 0

while True:
    if check_ppe():
        print("✅ PPE OK - Opening gate")
        GPIO.output(GREEN_LED, GPIO.HIGH)
        GPIO.output(RED_LED, GPIO.LOW)
        GPIO.output(RELAY_PIN, GPIO.HIGH)
        sleep(5)
        GPIO.output(RELAY_PIN, GPIO.LOW)
    else:
        print("❌ No PPE - Gate locked")
        GPIO.output(RED_LED, GPIO.HIGH)
        GPIO.output(GREEN_LED, GPIO.LOW)
    
    sleep(2)
```

### Example 3: ESP32 Environmental Sensors

```cpp
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

#define DHT_PIN 4
#define DHT_TYPE DHT22
#define MQ135_PIN 34  // Analog input

DHT dht(DHT_PIN, DHT_TYPE);
WiFiClient espClient;
PubSubClient client(espClient);

void setup() {
  dht.begin();
  WiFi.begin("YourWiFi", "password");
  client.setServer("192.168.1.100", 1883);
}

void loop() {
  float temp = dht.readTemperature();
  float humidity = dht.readHumidity();
  int airQuality = analogRead(MQ135_PIN);
  
  // Publish sensor data
  String payload = "{\"temperature\":" + String(temp) + 
                   ",\"humidity\":" + String(humidity) + 
                   ",\"air_quality\":" + String(airQuality) + "}";
  
  client.publish("worksafe/sensors/zone_a/data", payload.c_str());
  
  delay(5000);  // Update every 5 seconds
}
```

---

## 🌐 Network Architecture

```
                    ┌─────────────────────────┐
                    │   WorkSafe Vision       │
                    │   Flask Server          │
                    │   (Port 5000)           │
                    └───────────┬─────────────┘
                                │
                    ┌───────────▼─────────────┐
                    │   Mosquitto MQTT        │
                    │   Broker (Port 1883)    │
                    └───────────┬─────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         │                      │                      │
    ┌────▼────┐          ┌──────▼──────┐       ┌──────▼──────┐
    │  ESP32  │          │ Raspberry   │       │   Jetson    │
    │ Buzzer  │          │  Pi Gate    │       │   Nano      │
    │  LEDs   │          │  Controller │       │  Edge AI    │
    └─────────┘          └─────────────┘       └─────────────┘
```

---

## 📊 MQTT Topics

| Topic | Direction | Purpose |
|-------|-----------|---------|
| `worksafe/violations/{severity}` | Publish | PPE violation alerts |
| `worksafe/actuators/buzzer` | Publish | Buzzer control |
| `worksafe/actuators/led` | Publish | LED control |
| `worksafe/actuators/gate` | Publish | Gate control |
| `worksafe/sensors/+/data` | Subscribe | Sensor readings |
| `worksafe/zones/{zone}/status` | Publish | Zone safety status |
| `worksafe/alerts/critical` | Publish | Critical alerts |

---

## 🧪 Testing

### Test MQTT Integration
```bash
# Terminal 1: Run WorkSafe Vision
python -m Worksafe-vision

# Terminal 2: Monitor MQTT traffic
mosquitto_sub -h localhost -t "worksafe/#" -v

# Terminal 3: Simulate sensor data
mosquitto_pub -h localhost -t "worksafe/sensors/test/data" \
  -m '{"temperature":42,"humidity":75,"air_quality":120}'
```

### Test Alert System
```python
from Worksafe-vision.iot import AlertSystem

alerts = AlertSystem()
alerts.trigger_alert('critical', 'test_worker', ['no_hardhat'])
# Check if buzzer sounds and LEDs light up
```

---

## 💰 Cost Estimate

| Component | Cost | Quantity | Total |
|-----------|------|----------|-------|
| Raspberry Pi 4 (4GB) | $55 | 1 | $55 |
| ESP32 Dev Boards | $12 | 3 | $36 |
| DHT22 Sensors | $5 | 3 | $15 |
| MQ-135 Sensors | $8 | 3 | $24 |
| Relay Modules | $3 | 2 | $6 |
| Buzzers & LEDs | $10 | 1 | $10 |
| USB Camera | $25 | 1 | $25 |
| **Total Basic Setup** | | | **$171** |

**Optional Upgrades:**
- NVIDIA Jetson Nano: +$100
- IP Cameras (PoE): +$80 each
- Display Board (32"): +$200

---

## 🐛 Troubleshooting

### MQTT Connection Failed
```bash
# Check broker status
sudo systemctl status mosquitto

# Test local connection
mosquitto_pub -h localhost -t test -m "hello"
```

### ESP32 Not Connecting
- Verify WiFi credentials
- Check MQTT broker IP address
- Ensure firewall allows port 1883

### Alerts Not Triggering
- Check MQTT topic subscriptions
- Verify ESP32 is subscribed to correct topics
- Test with `mosquitto_pub` command

---

## 📚 Further Reading

- [MQTT Protocol Basics](https://mqtt.org/)
- [ESP32 Arduino Core](https://github.com/espressif/arduino-esp32)
- [Raspberry Pi GPIO Guide](https://www.raspberrypi.org/documentation/usage/gpio/)
- [NVIDIA Jetson Getting Started](https://developer.nvidia.com/embedded/learn/get-started-jetson-nano-devkit)

---

## 🆘 Support

For IoT integration issues:
1. Check MQTT broker logs: `/var/log/mosquitto/mosquitto.log`
2. Verify network connectivity
3. Test with MQTT clients (mosquitto_pub/sub)
4. Check hardware connections (GPIO pins, power supply)

---

**Ready to deploy!** 🚀 Start with the basic alert system and expand from there.
