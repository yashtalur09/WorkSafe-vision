/*
 * WorkSafe Vision - ESP32 Alert Controller
 * 
 * This firmware enables an ESP32 to act as a hardware alert system,
 * receiving MQTT commands from WorkSafe Vision and controlling:
 * - Buzzer for audio alerts
 * - RGB LEDs for visual status indicators
 * 
 * Hardware Required:
 * - ESP32 Dev Board
 * - Active buzzer module
 * - 3x LEDs (Red, Amber/Yellow, Green) with 220Ω resistors
 * 
 * Libraries Required (install via Arduino Library Manager):
 * - WiFi (built-in)
 * - PubSubClient by Nick O'Leary
 * 
 * Author: WorkSafe Vision IoT Module
 * License: MIT
 */

#include <WiFi.h>
#include <PubSubClient.h>

// ============================================================================
// CONFIGURATION - MODIFY THESE VALUES
// ============================================================================

// WiFi credentials
const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// MQTT Broker (WorkSafe Vision server IP)
const char* MQTT_SERVER = "192.168.1.100";  // Change to your server IP
const int MQTT_PORT = 1883;
const char* MQTT_CLIENT_ID = "worksafe_esp32_alerts";

// GPIO Pin assignments
#define BUZZER_PIN 5
#define RED_LED 18
#define AMBER_LED 19
#define GREEN_LED 21

// Optional: Built-in LED for connection status
#define STATUS_LED 2

// ============================================================================
// GLOBAL VARIABLES
// ============================================================================

WiFiClient espClient;
PubSubClient mqttClient(espClient);

unsigned long lastReconnectAttempt = 0;
bool buzzerActive = false;
unsigned long buzzerStopTime = 0;

// ============================================================================
// SETUP
// ============================================================================

void setup() {
  // Initialize serial for debugging
  Serial.begin(115200);
  delay(100);
  Serial.println("\n\n=================================");
  Serial.println("WorkSafe Vision Alert Controller");
  Serial.println("=================================\n");
  
  // Initialize GPIO pins
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(AMBER_LED, OUTPUT);
  pinMode(GREEN_LED, OUTPUT);
  pinMode(STATUS_LED, OUTPUT);
  
  // Turn off all outputs initially
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(RED_LED, LOW);
  digitalWrite(AMBER_LED, LOW);
  digitalWrite(GREEN_LED, LOW);
  
  // Start with green LED (safe status)
  digitalWrite(GREEN_LED, HIGH);
  
  // Connect to WiFi
  setupWiFi();
  
  // Setup MQTT
  mqttClient.setServer(MQTT_SERVER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
  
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
    digitalWrite(STATUS_LED, !digitalRead(STATUS_LED)); // Blink while connecting
    attempts++;
  }
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\n✅ WiFi connected!");
    Serial.print("   IP address: ");
    Serial.println(WiFi.localIP());
    digitalWrite(STATUS_LED, HIGH);
  } else {
    Serial.println("\n❌ WiFi connection failed!");
    digitalWrite(STATUS_LED, LOW);
  }
}

// ============================================================================
// MQTT CALLBACK (Message Handler)
// ============================================================================

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  // Convert payload to string
  String message = "";
  for (unsigned int i = 0; i < length; i++) {
    message += (char)payload[i];
  }
  
  Serial.print("📨 Message on [");
  Serial.print(topic);
  Serial.print("]: ");
  Serial.println(message);
  
  // Handle different topics
  String topicStr = String(topic);
  
  // -------------------------------------------------------------------------
  // Buzzer Control
  // -------------------------------------------------------------------------
  if (topicStr == "worksafe/actuators/buzzer") {
    if (message.indexOf("on") >= 0 || message.indexOf("\"action\":\"on\"") >= 0) {
      // Parse duration from JSON if present (default 3 seconds)
      int duration = 3000;
      int durationIndex = message.indexOf("\"duration\":");
      if (durationIndex >= 0) {
        duration = message.substring(durationIndex + 11, durationIndex + 15).toInt() * 1000;
      }
      
      activateBuzzer(duration);
    } else {
      deactivateBuzzer();
    }
  }
  
  // -------------------------------------------------------------------------
  // LED Control
  // -------------------------------------------------------------------------
  else if (topicStr == "worksafe/actuators/led") {
    // Turn off all LEDs first
    digitalWrite(RED_LED, LOW);
    digitalWrite(AMBER_LED, LOW);
    digitalWrite(GREEN_LED, LOW);
    
    // Parse color
    if (message.indexOf("red") >= 0) {
      Serial.println("🔴 Red LED activated");
      digitalWrite(RED_LED, HIGH);
      
      // Flash mode
      if (message.indexOf("flash") >= 0) {
        flashLED(RED_LED, 10);
      }
    }
    else if (message.indexOf("amber") >= 0 || message.indexOf("yellow") >= 0) {
      Serial.println("🟠 Amber LED activated");
      digitalWrite(AMBER_LED, HIGH);
      
      if (message.indexOf("flash") >= 0) {
        flashLED(AMBER_LED, 10);
      }
    }
    else if (message.indexOf("green") >= 0) {
      Serial.println("🟢 Green LED activated");
      digitalWrite(GREEN_LED, HIGH);
    }
    else if (message.indexOf("off") >= 0) {
      Serial.println("LED off");
      // Already turned off above
    }
  }
  
  // -------------------------------------------------------------------------
  // Violation Alerts (composite)
  // -------------------------------------------------------------------------
  else if (topicStr == "worksafe/alerts" || topicStr.startsWith("worksafe/violations/")) {
    // Determine severity from topic or message
    if (topicStr.indexOf("critical") >= 0 || message.indexOf("\"severity\":\"critical\"") >= 0) {
      Serial.println("🚨 CRITICAL ALERT!");
      digitalWrite(RED_LED, HIGH);
      activateBuzzer(5000);  // 5 seconds for critical
      flashLED(RED_LED, 15);
    }
    else if (topicStr.indexOf("warning") >= 0 || message.indexOf("\"severity\":\"warning\"") >= 0) {
      Serial.println("⚠️ Warning alert");
      digitalWrite(AMBER_LED, HIGH);
      flashLED(AMBER_LED, 8);
    }
  }
  
  // -------------------------------------------------------------------------
  // Clear all alerts
  // -------------------------------------------------------------------------
  else if (topicStr == "worksafe/alerts/clear") {
    Serial.println("✅ Clearing all alerts");
    clearAllAlerts();
  }
}

// ============================================================================
// MQTT CONNECTION
// ============================================================================

boolean mqttReconnect() {
  Serial.print("🔌 Connecting to MQTT broker...");
  
  if (mqttClient.connect(MQTT_CLIENT_ID)) {
    Serial.println("connected!");
    
    // Subscribe to all relevant topics
    mqttClient.subscribe("worksafe/actuators/buzzer");
    mqttClient.subscribe("worksafe/actuators/led");
    mqttClient.subscribe("worksafe/alerts");
    mqttClient.subscribe("worksafe/alerts/clear");
    mqttClient.subscribe("worksafe/violations/#");
    
    Serial.println("✅ Subscribed to alert topics");
    
    // Publish online status
    mqttClient.publish("worksafe/devices/esp32_alerts/status", "online");
    
    // Flash green LED to indicate successful connection
    for (int i = 0; i < 3; i++) {
      digitalWrite(GREEN_LED, HIGH);
      delay(200);
      digitalWrite(GREEN_LED, LOW);
      delay(200);
    }
    digitalWrite(GREEN_LED, HIGH);  // Leave on
    
    return true;
  }
  
  Serial.print("failed, rc=");
  Serial.println(mqttClient.state());
  return false;
}

// ============================================================================
// ALERT FUNCTIONS
// ============================================================================

void activateBuzzer(int duration_ms) {
  Serial.print("🔊 Buzzer ON for ");
  Serial.print(duration_ms);
  Serial.println("ms");
  
  digitalWrite(BUZZER_PIN, HIGH);
  buzzerActive = true;
  buzzerStopTime = millis() + duration_ms;
}

void deactivateBuzzer() {
  digitalWrite(BUZZER_PIN, LOW);
  buzzerActive = false;
  Serial.println("🔇 Buzzer OFF");
}

void flashLED(int pin, int count) {
  for (int i = 0; i < count; i++) {
    digitalWrite(pin, HIGH);
    delay(100);
    digitalWrite(pin, LOW);
    delay(100);
  }
  digitalWrite(pin, HIGH);  // Leave on
}

void clearAllAlerts() {
  deactivateBuzzer();
  digitalWrite(RED_LED, LOW);
  digitalWrite(AMBER_LED, LOW);
  digitalWrite(GREEN_LED, HIGH);  // Return to safe status
}

// ============================================================================
// MAIN LOOP
// ============================================================================

void loop() {
  // Ensure WiFi stays connected
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("⚠️ WiFi disconnected, reconnecting...");
    setupWiFi();
  }
  
  // Maintain MQTT connection
  if (!mqttClient.connected()) {
    unsigned long now = millis();
    if (now - lastReconnectAttempt > 5000) {  // Try every 5 seconds
      lastReconnectAttempt = now;
      if (mqttReconnect()) {
        lastReconnectAttempt = 0;
      }
    }
  } else {
    mqttClient.loop();
  }
  
  // Handle buzzer auto-off
  if (buzzerActive && millis() >= buzzerStopTime) {
    deactivateBuzzer();
  }
  
  // Small delay to prevent watchdog issues
  delay(10);
}

// ============================================================================
// DEBUGGING HELPERS
// ============================================================================

void printStatus() {
  Serial.println("\n--- System Status ---");
  Serial.print("WiFi: ");
  Serial.println(WiFi.status() == WL_CONNECTED ? "Connected" : "Disconnected");
  Serial.print("MQTT: ");
  Serial.println(mqttClient.connected() ? "Connected" : "Disconnected");
  Serial.print("IP: ");
  Serial.println(WiFi.localIP());
  Serial.println("--------------------\n");
}
