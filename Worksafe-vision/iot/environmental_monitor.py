"""
Environmental Sensor Monitoring

Collects and analyzes environmental data (temperature, humidity, air quality, noise)
from IoT sensors deployed across the worksite.
"""

import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import deque
from .mqtt_bridge import get_mqtt_bridge


class EnvironmentalMonitor:
    """
    Monitor environmental conditions across worksite zones.
    
    Integrates with:
    - DHT22 temperature/humidity sensors
    - MQ-135 air quality sensors
    - Sound level meters
    - All deployed on ESP32/ESP8266 devices
    """
    
    def __init__(self, mqtt_broker: str = 'localhost', history_hours: int = 24):
        self.mqtt = get_mqtt_bridge(mqtt_broker)
        self.logger = logging.getLogger(__name__)
        
        # Store sensor data with time-series
        self.sensor_data: Dict[str, deque] = {}
        self.history_hours = history_hours
        
        # Hazard thresholds
        self.thresholds = {
            'temperature': {'warning': 35, 'critical': 40},  # Celsius
            'humidity': {'warning': 80, 'critical': 90},  # Percentage
            'air_quality': {'warning': 150, 'critical': 250},  # AQI
            'noise_level': {'warning': 85, 'critical': 95}  # dB
        }
        
        # Subscribe to sensor topics
        self._subscribe_sensors()
    
    def _subscribe_sensors(self):
        """Subscribe to all sensor MQTT topics"""
        # Subscribe to sensor data from all zones
        self.mqtt.subscribe('worksafe/sensors/+/temperature', self._handle_temperature)
        self.mqtt.subscribe('worksafe/sensors/+/humidity', self._handle_humidity)
        self.mqtt.subscribe('worksafe/sensors/+/air_quality', self._handle_air_quality)
        self.mqtt.subscribe('worksafe/sensors/+/noise', self._handle_noise)
        
        # Composite sensor data (ESP32 sending all at once)
        self.mqtt.subscribe('worksafe/sensors/+/data', self._handle_sensor_data)
        
        self.logger.info("📡 Subscribed to environmental sensor topics")
    
    def _handle_sensor_data(self, topic: str, payload: str):
        """Handle composite sensor data from ESP32"""
        try:
            data = json.loads(payload)
            zone = topic.split('/')[2]  # Extract zone from topic
            
            timestamp = datetime.now()
            
            # Store each metric
            for metric in ['temperature', 'humidity', 'air_quality', 'noise_level']:
                if metric in data:
                    self._store_reading(zone, metric, data[metric], timestamp)
            
            # Check for hazardous conditions
            self._check_hazards(zone, data)
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON from sensor: {e}")
    
    def _handle_temperature(self, topic: str, payload: str):
        """Handle temperature reading"""
        zone = topic.split('/')[2]
        value = float(payload)
        self._store_reading(zone, 'temperature', value, datetime.now())
    
    def _handle_humidity(self, topic: str, payload: str):
        """Handle humidity reading"""
        zone = topic.split('/')[2]
        value = float(payload)
        self._store_reading(zone, 'humidity', value, datetime.now())
    
    def _handle_air_quality(self, topic: str, payload: str):
        """Handle air quality reading"""
        zone = topic.split('/')[2]
        value = float(payload)
        self._store_reading(zone, 'air_quality', value, datetime.now())
    
    def _handle_noise(self, topic: str, payload: str):
        """Handle noise level reading"""
        zone = topic.split('/')[2]
        value = float(payload)
        self._store_reading(zone, 'noise_level', value, datetime.now())
    
    def _store_reading(self, zone: str, metric: str, value: float, timestamp: datetime):
        """Store sensor reading in time-series buffer"""
        key = f"{zone}:{metric}"
        
        if key not in self.sensor_data:
            self.sensor_data[key] = deque(maxlen=1000)  # Keep last 1000 readings
        
        self.sensor_data[key].append({
            'value': value,
            'timestamp': timestamp
        })
        
        # Cleanup old data
        self._cleanup_old_data(key)
    
    def _cleanup_old_data(self, key: str):
        """Remove readings older than history_hours"""
        cutoff = datetime.now() - timedelta(hours=self.history_hours)
        
        while self.sensor_data[key] and self.sensor_data[key][0]['timestamp'] < cutoff:
            self.sensor_data[key].popleft()
    
    def _check_hazards(self, zone: str, data: dict):
        """Check if any environmental parameter exceeds safe thresholds"""
        alerts = []
        
        for metric, value in data.items():
            if metric not in self.thresholds:
                continue
            
            thresholds = self.thresholds[metric]
            
            if value >= thresholds['critical']:
                severity = 'critical'
                alerts.append((metric, value, severity))
                self.logger.error(f"🚨 CRITICAL: {metric} = {value} in zone {zone}")
            elif value >= thresholds['warning']:
                severity = 'warning'
                alerts.append((metric, value, severity))
                self.logger.warning(f"⚠️ WARNING: {metric} = {value} in zone {zone}")
        
        # Publish hazard alerts
        if alerts:
            self._publish_hazard_alert(zone, alerts)
    
    def _publish_hazard_alert(self, zone: str, alerts: List[tuple]):
        """Publish environmental hazard alert"""
        alert_data = {
            'zone': zone,
            'hazards': [
                {'metric': metric, 'value': value, 'severity': severity}
                for metric, value, severity in alerts
            ],
            'timestamp': datetime.now().isoformat()
        }
        
        # Determine overall severity
        severities = [a[2] for a in alerts]
        overall_severity = 'critical' if 'critical' in severities else 'warning'
        
        self.mqtt.publish(f'worksafe/hazards/{zone}', alert_data)
        self.mqtt.publish(f'worksafe/alerts/{overall_severity}', alert_data)
        
        # Trigger LED/buzzer alerts
        if overall_severity == 'critical':
            self.mqtt.trigger_buzzer(duration_seconds=5)
            self.mqtt.set_led_status('red', 'flash')
    
    def get_current_conditions(self, zone: str) -> dict:
        """Get current environmental conditions for a zone"""
        conditions = {}
        
        for metric in ['temperature', 'humidity', 'air_quality', 'noise_level']:
            key = f"{zone}:{metric}"
            if key in self.sensor_data and self.sensor_data[key]:
                latest = self.sensor_data[key][-1]
                conditions[metric] = {
                    'value': latest['value'],
                    'timestamp': latest['timestamp'].isoformat(),
                    'status': self._get_status(metric, latest['value'])
                }
        
        return conditions
    
    def _get_status(self, metric: str, value: float) -> str:
        """Determine if value is safe/warning/critical"""
        if metric not in self.thresholds:
            return 'unknown'
        
        thresholds = self.thresholds[metric]
        
        if value >= thresholds['critical']:
            return 'critical'
        elif value >= thresholds['warning']:
            return 'warning'
        else:
            return 'safe'
    
    def get_historical_data(self, zone: str, metric: str, hours: int = 1) -> List[dict]:
        """Get historical sensor data"""
        key = f"{zone}:{metric}"
        
        if key not in self.sensor_data:
            return []
        
        cutoff = datetime.now() - timedelta(hours=hours)
        
        return [
            {
                'value': reading['value'],
                'timestamp': reading['timestamp'].isoformat()
            }
            for reading in self.sensor_data[key]
            if reading['timestamp'] >= cutoff
        ]
    
    def get_correlation_with_violations(self, zone: str, start_time: datetime, end_time: datetime) -> dict:
        """
        Get environmental conditions during a specific time period.
        Useful for correlating with PPE violations.
        
        Args:
            zone: Zone identifier
            start_time: Start of time range
            end_time: End of time range
        
        Returns:
            dict: Average environmental conditions during period
        """
        conditions = {}
        
        for metric in ['temperature', 'humidity', 'air_quality', 'noise_level']:
            key = f"{zone}:{metric}"
            
            if key not in self.sensor_data:
                continue
            
            # Filter readings in time range
            readings = [
                r['value'] for r in self.sensor_data[key]
                if start_time <= r['timestamp'] <= end_time
            ]
            
            if readings:
                conditions[metric] = {
                    'average': sum(readings) / len(readings),
                    'min': min(readings),
                    'max': max(readings),
                    'sample_count': len(readings)
                }
        
        return conditions
    
    def get_zone_summary(self, zone: str) -> dict:
        """Get comprehensive summary for a zone"""
        current = self.get_current_conditions(zone)
        
        # Calculate averages over last hour
        averages = {}
        for metric in ['temperature', 'humidity', 'air_quality', 'noise_level']:
            historical = self.get_historical_data(zone, metric, hours=1)
            if historical:
                values = [h['value'] for h in historical]
                averages[metric] = {
                    'avg_1h': sum(values) / len(values),
                    'min_1h': min(values),
                    'max_1h': max(values)
                }
        
        return {
            'zone': zone,
            'current': current,
            'averages_1h': averages,
            'timestamp': datetime.now().isoformat()
        }
