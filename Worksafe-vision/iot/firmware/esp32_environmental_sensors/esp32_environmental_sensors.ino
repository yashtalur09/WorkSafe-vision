/*
 * WorkSafe Vision - ESP32 Environmental Sensor Station
 * 
 * Monitors environmental conditions and publishes to MQTT:
 * - Temperature (DHT22)
 * - Humidity (DHT22)
 * - Air Quality (MQ-135)
 * - Noise Level (Sound sensor)
 * 
 * Hardware Required:
 * - ESP32 Dev Board
 * - DHT22 temperature/humidity sensor
 * - MQ-135 air quality sensor (analog)
 * - Sound sensor module (analog)
 * 
 * Libraries Required:
 * - WiFi (built-in)
 * - PubSubClient
 * - DHT sensor library by Adafruit
 * 
 * Wiring:
 * - DHT22 Data → GPIO 4
 * - MQ-135 Analog Out → GPIO 34 (ADC1_CH6)
 * - Sound Sensor Analog Out → GPIO 35 (ADC1_CH7)
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <DHT.h>

// ============================================================================
// CONFIGURATION
// ============================================================================

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* MQTT_SERVER = "192.168.1.100";
const int MQTT_PORT = 1883;
const char* MQTT_CLIENT_ID = "worksafe_sensors_zone_a";

// Zone identifier (change for each deployment location)
const char* ZONE_ID = "zone_a";

// GPIO Pins
#define DHT_PIN 4
#define DHT_TYPE DHT22
#define MQ135_PIN 34  // Analog input
#define SOUND_PIN 35  // Analog input

// Sensor reading interval (milliseconds)
const unsigned long READING_INTERVAL = 5000;  // 5 seconds

// ============================================================================
// GLOBAL VARIABLES
// ============================================================================

WiFiClient espClient;
PubSubClient mqttClient(espClient);
DHT dht(DHT_PIN, DHT_TYPE);

unsigned long lastReadingTime = 0;
unsigned long lastReconnectAttempt = 0;

// ============================================================================
// SETUP
// ============================================================================

void setup() {
  Serial.begin(115200);
  delay(100);
  
  Serial.println("\n\n=======================================");
  Serial.println("WorkSafe Vision Environmental Monitor");
  Serial.print("Zone: ");
  Serial.println(ZONE_ID);
  Serial.println("=======================================\n");
  
  // Initialize sensors
  dht.begin();
  pinMode(MQ135_PIN, INPUT);
  pinMode(SOUND_PIN, INPUT);
  
  // Connect to WiFi
  setupWiFi();
  
  // Setup MQTT
  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);
  
  Serial.println("✅ Setup complete\n");
}

// ============================================================================
// WIFI CONNECTION
// ============================================================================

void setupWiFi() {
  delay(10);
  Serial.print("🌐 Connecting to WiFi: ");
  Serial.println(WIFI_SSID);
  
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(500);
    Serial.print(".");
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n✅ WiFi connected!");
    Serial.print("   IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("\n❌ WiFi connection failed!");
  }
}

// ============================================================================
// MQTT CONNECTION
// ============================================================================

boolean mqttReconnect() {
  Serial.print("🔌 Connecting to MQTT broker...");
  
  if (mqttClient.connect(MQTT_CLIENT_ID)) {
    Serial.println("connected!");
    
    // Publish online status
    String statusTopic = "worksafe/sensors/" + String(ZONE_ID) + "/status";
    mqttClient.publish(statusTopic.c_str(), "online");
    
    return true;
  }
  
  Serial.print("failed, rc=");
  Serial.println(mqttClient.state());
  return false;
}

// ============================================================================
// SENSOR READING FUNCTIONS
// ============================================================================

float readTemperature() {
  float temp = dht.readTemperature();
  if (isnan(temp)) {
    Serial.println("⚠️ Failed to read temperature");
    return -999;
  }
  return temp;
}

float readHumidity() {
  float humidity = dht.readHumidity();
  if (isnan(humidity)) {
    Serial.println("⚠️ Failed to read humidity");
    return -999;
  }
  return humidity;
}

int readAirQuality() {
  // MQ-135 returns 0-4095 (12-bit ADC)
  // Higher values = worse air quality
  int raw = analogRead(MQ135_PIN);
  
  // Convert to approximate AQI (simplified)
  // This is a rough approximation; calibrate for your sensor
  int aqi = map(raw, 0, 4095, 0, 500);
  
  return aqi;
}

float readNoiseLevel() {
  // Sound sensor analog output
  // Sample multiple times for average
  long sum = 0;
  const int samples = 100;
  
  for (int i = 0; i < samples; i++) {
    sum += analogRead(SOUND_PIN);
    delayMicroseconds(100);
  }
  
  int avg = sum / samples;
  
  // Convert to approximate dB (simplified)
  // Calibrate based on your sensor
  float db = map(avg, 0, 4095, 30, 120);
  
  return db;
}

// ============================================================================
// PUBLISH SENSOR DATA
// ============================================================================

void publishSensorData() {
  // Read all sensors
  float temp = readTemperature();
  float humidity = readHumidity();
  int airQuality = readAirQuality();
  float noiseLevel = readNoiseLevel();
  
  // Print to serial
  Serial.println("📊 Sensor readings:");
  Serial.print("   Temperature: "); Serial.print(temp); Serial.println(" °C");
  Serial.print("   Humidity: "); Serial.print(humidity); Serial.println(" %");
  Serial.print("   Air Quality: "); Serial.print(airQuality); Serial.println(" AQI");
  Serial.print("   Noise Level: "); Serial.print(noiseLevel); Serial.println(" dB");
  
  // Create JSON payload
  String payload = "{";
  payload += "\"temperature\":" + String(temp, 1) + ",";
  payload += "\"humidity\":" + String(humidity, 1) + ",";
  payload += "\"air_quality\":" + String(airQuality) + ",";
  payload += "\"noise_level\":" + String(noiseLevel, 1) + ",";
  payload += "\"zone\":\"" + String(ZONE_ID) + "\",";
  payload += "\"timestamp\":" + String(millis());
  payload += "}";
  
  // Publish composite data
  String compositeTopic = "worksafe/sensors/" + String(ZONE_ID) + "/data";
  mqttClient.publish(compositeTopic.c_str(), payload.c_str());
  
  // Also publish individual topics (optional, for direct access)
  String tempTopic = "worksafe/sensors/" + String(ZONE_ID) + "/temperature";
  mqttClient.publish(tempTopic.c_str(), String(temp).c_str());
  
  String humidityTopic = "worksafe/sensors/" + String(ZONE_ID) + "/humidity";
  mqttClient.publish(humidityTopic.c_str(), String(humidity).c_str());
  
  String aqTopic = "worksafe/sensors/" + String(ZONE_ID) + "/air_quality";
  mqttClient.publish(aqTopic.c_str(), String(airQuality).c_str());
  
  String noiseTopic = "worksafe/sensors/" + String(ZONE_ID) + "/noise";
  mqttClient.publish(noiseTopic.c_str(), String(noiseLevel).c_str());
  
  Serial.println("✅ Data published\n");
}

// ============================================================================
// MAIN LOOP
// ============================================================================

void loop() {
  // Maintain WiFi connection
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("⚠️ WiFi disconnected, reconnecting...");
    setupWiFi();
  }
  
  // Maintain MQTT connection
  if (!mqttClient.connected()) {
    unsigned long now = millis();
    if (now - lastReconnectAttempt > 5000) {
      lastReconnectAttempt = now;
      if (mqttReconnect()) {
        lastReconnectAttempt = 0;
      }
    }
  } else {
    mqttClient.loop();
  }
  
  // Read and publish sensors at interval
  unsigned long now = millis();
  if (now - lastReadingTime >= READING_INTERVAL) {
    lastReadingTime = now;
    
    if (mqttClient.connected()) {
      publishSensorData();
    } else {
      Serial.println("⚠️ MQTT not connected, skipping reading");
    }
  }
  
  delay(10);
}
