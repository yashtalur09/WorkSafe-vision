"""
Alert System Integration

Manages physical alerts (buzzers, LEDs, speakers) and notifications
based on PPE violation severity.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List
from .mqtt_bridge import get_mqtt_bridge


class AlertSystem:
    """
    Manages hardware alerts for safety violations.
    
    Features:
    - Escalating alerts based on severity
    - Debouncing to avoid alert spam
    - Zone-specific alert targeting
    - Alert history tracking
    """
    
    def __init__(self, mqtt_broker: str = 'localhost', mqtt_port: int = 1883):
        self.mqtt = get_mqtt_bridge(mqtt_broker, mqtt_port)
        self.logger = logging.getLogger(__name__)
        
        # Alert debouncing: don't repeat same alert within cooldown
        self.alert_history: List[Dict] = []
        self.cooldown_seconds = 30  # Don't repeat alert within 30s
        
        # Alert patterns for different severities
        self.alert_patterns = {
            'safe': {
                'led_color': 'green',
                'led_mode': 'solid',
                'buzzer': False,
                'voice': False
            },
            'warning': {
                'led_color': 'amber',
                'led_mode': 'flash',
                'buzzer': False,
                'voice': True,
                'voice_message': 'warning_ppe'
            },
            'critical': {
                'led_color': 'red',
                'led_mode': 'flash',
                'buzzer': True,
                'buzzer_duration': 3,
                'voice': True,
                'voice_message': 'critical_ppe'
            }
        }
    
    def trigger_alert(self, severity: str, worker_id: str, violations: List[str], zone: str = 'default'):
        """
        Trigger hardware alerts based on violation severity
        
        Args:
            severity: 'safe', 'warning', or 'critical'
            worker_id: Worker identifier
            violations: List of violations ['no_hardhat', 'no_vest']
            zone: Zone ID for targeted alerts
        """
        # Check if we already alerted recently (debouncing)
        if self._is_duplicate_alert(worker_id, violations, severity):
            self.logger.debug(f"Skipping duplicate alert for worker {worker_id}")
            return
        
        # Get alert pattern
        pattern = self.alert_patterns.get(severity, self.alert_patterns['warning'])
        
        self.logger.info(f"🚨 Triggering {severity} alert for worker {worker_id} in zone {zone}")
        
        # Publish violation event
        self.mqtt.publish_violation(severity, worker_id, violations)
        
        # Control LED indicators
        self.mqtt.set_led_status(pattern['led_color'], pattern['led_mode'])
        
        # Activate buzzer for critical alerts
        if pattern.get('buzzer'):
            self.mqtt.trigger_buzzer(pattern.get('buzzer_duration', 3))
        
        # Trigger voice announcement
        if pattern.get('voice'):
            self._trigger_voice_alert(pattern['voice_message'], violations, zone)
        
        # Record alert in history
        self._record_alert(worker_id, violations, severity, zone)
    
    def _is_duplicate_alert(self, worker_id: str, violations: List[str], severity: str) -> bool:
        """Check if this alert was recently triggered (debouncing)"""
        cutoff_time = datetime.now() - timedelta(seconds=self.cooldown_seconds)
        
        for alert in self.alert_history:
            if (alert['worker_id'] == worker_id and 
                alert['violations'] == violations and
                alert['severity'] == severity and
                alert['timestamp'] > cutoff_time):
                return True
        
        return False
    
    def _record_alert(self, worker_id: str, violations: List[str], severity: str, zone: str):
        """Record alert in history for debouncing"""
        self.alert_history.append({
            'worker_id': worker_id,
            'violations': violations,
            'severity': severity,
            'zone': zone,
            'timestamp': datetime.now()
        })
        
        # Cleanup old alerts (keep last 100)
        if len(self.alert_history) > 100:
            self.alert_history = self.alert_history[-100:]
    
    def _trigger_voice_alert(self, message_type: str, violations: List[str], zone: str):
        """Trigger voice announcement over speakers"""
        # Map violations to voice messages
        message_map = {
            'warning_ppe': 'Attention: Please check your safety equipment',
            'critical_ppe': 'Warning: Critical safety violation detected. Correct immediately.',
            'no_hardhat': 'Hard hat required in this area',
            'no_vest': 'Safety vest must be worn',
            'no_mask': 'Face mask is required'
        }
        
        # Send to voice announcement system
        self.mqtt.publish(f'worksafe/voice/{zone}', {
            'message_type': message_type,
            'violations': violations,
            'text': self._get_violation_message(violations)
        })
    
    def _get_violation_message(self, violations: List[str]) -> str:
        """Generate human-readable violation message"""
        violation_names = {
            'NO-Hardhat': 'hard hat',
            'NO-Mask': 'face mask',
            'NO-Safety Vest': 'safety vest'
        }
        
        items = [violation_names.get(v, v) for v in violations]
        
        if len(items) == 1:
            return f"Please wear your {items[0]}"
        elif len(items) == 2:
            return f"Please wear your {items[0]} and {items[1]}"
        else:
            return f"Please wear your {', '.join(items[:-1])}, and {items[-1]}"
    
    def set_zone_status(self, zone: str, status: str):
        """
        Set overall zone safety status
        
        Args:
            zone: Zone identifier
            status: 'safe', 'warning', 'critical'
        """
        self.mqtt.publish(f'worksafe/zones/{zone}/status', {
            'status': status,
            'timestamp': datetime.now().isoformat()
        })
    
    def clear_alerts(self, zone: str = None):
        """Clear all alerts (turn off buzzers, reset LEDs)"""
        if zone:
            topic = f'worksafe/zones/{zone}/clear'
        else:
            topic = 'worksafe/alerts/clear'
        
        self.mqtt.publish(topic, {'action': 'clear'})
        self.mqtt.set_led_status('green', 'solid')
        self.logger.info(f"✅ Alerts cleared for zone: {zone or 'all'}")


# Convenience function for quick integration
def create_alert_system(mqtt_broker: str = 'localhost') -> AlertSystem:
    """Create and return a configured alert system"""
    return AlertSystem(mqtt_broker=mqtt_broker)
