"""
MQTT Bridge for IoT Device Communication

Connects WorkSafe Vision with hardware devices via MQTT protocol.
Supports publishing violations, alerts, and receiving sensor data.
"""

import json
import logging
from typing import Callable, Dict, Optional
from datetime import datetime

try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False
    logging.warning("paho-mqtt not installed. IoT features disabled. Install: pip install paho-mqtt")


class MQTTBridge:
    """
    Central MQTT bridge for all IoT communications.
    
    Usage:
        bridge = MQTTBridge(broker='localhost', port=1883)
        bridge.connect()
        bridge.publish_violation('critical', worker_data)
        bridge.subscribe('worksafe/sensors/#', sensor_callback)
    """
    
    def __init__(self, broker: str = 'localhost', port: int = 1883, client_id: str = 'worksafe-vision'):
        if not MQTT_AVAILABLE:
            raise ImportError("paho-mqtt is required for MQTT features")
        
        self.broker = broker
        self.port = port
        self.client = mqtt.Client(client_id=client_id)
        self.connected = False
        
        # Setup callbacks
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        
        self.message_handlers: Dict[str, Callable] = {}
        self.logger = logging.getLogger(__name__)
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker"""
        if rc == 0:
            self.connected = True
            self.logger.info(f"✅ Connected to MQTT broker at {self.broker}:{self.port}")
        else:
            self.logger.error(f"❌ Failed to connect to MQTT broker. Return code: {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from broker"""
        self.connected = False
        if rc != 0:
            self.logger.warning(f"⚠️ Unexpected disconnect from MQTT broker. Code: {rc}")
    
    def _on_message(self, client, userdata, msg):
        """Route incoming messages to registered handlers"""
        topic = msg.topic
        payload = msg.payload.decode('utf-8')
        
        # Find matching handler
        for pattern, handler in self.message_handlers.items():
            if self._topic_matches(topic, pattern):
                try:
                    handler(topic, payload)
                except Exception as e:
                    self.logger.error(f"Error in message handler for {topic}: {e}")
    
    def _topic_matches(self, topic: str, pattern: str) -> bool:
        """Check if topic matches pattern (supports # and + wildcards)"""
        topic_parts = topic.split('/')
        pattern_parts = pattern.split('/')
        
        if len(pattern_parts) > len(topic_parts):
            return False
        
        for i, pattern_part in enumerate(pattern_parts):
            if pattern_part == '#':
                return True
            if pattern_part == '+':
                continue
            if i >= len(topic_parts) or pattern_part != topic_parts[i]:
                return False
        
        return len(topic_parts) == len(pattern_parts)
    
    def connect(self):
        """Connect to MQTT broker"""
        try:
            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()
            self.logger.info(f"🔌 Connecting to MQTT broker {self.broker}:{self.port}...")
        except Exception as e:
            self.logger.error(f"Failed to connect to MQTT broker: {e}")
            raise
    
    def disconnect(self):
        """Disconnect from broker"""
        self.client.loop_stop()
        self.client.disconnect()
        self.logger.info("Disconnected from MQTT broker")
    
    def publish(self, topic: str, payload: dict, qos: int = 1):
        """
        Publish message to MQTT topic
        
        Args:
            topic: MQTT topic (e.g., 'worksafe/alerts/critical')
            payload: Dictionary to be JSON-encoded
            qos: Quality of Service (0, 1, or 2)
        """
        if not self.connected:
            self.logger.warning(f"Not connected to broker. Message to {topic} dropped.")
            return
        
        json_payload = json.dumps(payload)
        result = self.client.publish(topic, json_payload, qos=qos)
        
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            self.logger.debug(f"📤 Published to {topic}: {payload}")
        else:
            self.logger.error(f"Failed to publish to {topic}")
    
    def subscribe(self, topic: str, handler: Callable, qos: int = 1):
        """
        Subscribe to MQTT topic with callback handler
        
        Args:
            topic: Topic pattern (supports + and # wildcards)
            handler: Callback function(topic: str, payload: str)
            qos: Quality of Service
        """
        self.message_handlers[topic] = handler
        self.client.subscribe(topic, qos=qos)
        self.logger.info(f"📥 Subscribed to {topic}")
    
    # Convenience methods for WorkSafe Vision
    
    def publish_violation(self, severity: str, worker_id: str, violations: list):
        """
        Publish PPE violation alert
        
        Args:
            severity: 'safe', 'warning', or 'critical'
            worker_id: Unique worker identifier
            violations: List of violation types ['no_hardhat', 'no_vest']
        """
        payload = {
            'severity': severity,
            'worker_id': worker_id,
            'violations': violations,
            'timestamp': datetime.now().isoformat()
        }
        
        self.publish(f'worksafe/violations/{severity}', payload)
        
        # Also publish to general alerts topic
        self.publish('worksafe/alerts', payload)
    
    def trigger_buzzer(self, duration_seconds: int = 3):
        """Activate buzzer on ESP32"""
        self.publish('worksafe/actuators/buzzer', {
            'action': 'on',
            'duration': duration_seconds
        })
    
    def set_led_status(self, color: str, mode: str = 'solid'):
        """
        Control LED indicators
        
        Args:
            color: 'red', 'amber', 'green'
            mode: 'solid', 'flash', 'off'
        """
        self.publish('worksafe/actuators/led', {
            'color': color,
            'mode': mode
        })
    
    def control_gate(self, action: str):
        """
        Control entry gate
        
        Args:
            action: 'open' or 'close'
        """
        self.publish('worksafe/actuators/gate', {
            'action': action,
            'timestamp': datetime.now().isoformat()
        })


# Singleton instance for app-wide use
_bridge_instance: Optional[MQTTBridge] = None

def get_mqtt_bridge(broker: str = 'localhost', port: int = 1883) -> MQTTBridge:
    """Get or create singleton MQTT bridge instance"""
    global _bridge_instance
    if _bridge_instance is None:
        _bridge_instance = MQTTBridge(broker, port)
        _bridge_instance.connect()
    return _bridge_instance
