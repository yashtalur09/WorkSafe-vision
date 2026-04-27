"""
Smart Gate/Access Control Integration

Controls entry gates based on PPE compliance.
Prevents workers from entering hazardous areas without proper safety equipment.
"""

import logging
from typing import Optional
from datetime import datetime
from .mqtt_bridge import get_mqtt_bridge


class GateController:
    """
    Access control system for entry gates.
    
    Features:
    - Automatic gate control based on PPE detection
    - Manual override capability
    - Entry/exit logging
    - Multi-zone support
    """
    
    def __init__(self, zone: str = 'main_entrance', mqtt_broker: str = 'localhost'):
        self.zone = zone
        self.mqtt = get_mqtt_bridge(mqtt_broker)
        self.logger = logging.getLogger(__name__)
        
        self.gate_open = False
        self.manual_override = False
        
        # Entry log
        self.entry_log = []
    
    def check_and_control(self, detection_result: dict) -> bool:
        """
        Check PPE compliance and control gate accordingly
        
        Args:
            detection_result: Detection output from detector.py
                {
                    'workers': [...],
                    'violations': [...],
                    'compliant_workers': int,
                    'total_workers': int
                }
        
        Returns:
            bool: True if gate was opened, False if denied
        """
        # Allow manual override
        if self.manual_override:
            self.logger.info("⚠️ Manual override active - gate control bypassed")
            return True
        
        violations = detection_result.get('violations', [])
        total_workers = detection_result.get('total_workers', 0)
        
        # Gate policy: No one may enter with violations
        if len(violations) == 0 and total_workers > 0:
            self.logger.info(f"✅ PPE compliant - Opening gate at {self.zone}")
            self.open_gate()
            self._log_entry(detection_result, granted=True)
            return True
        elif len(violations) > 0:
            self.logger.warning(f"❌ PPE violations detected - Gate locked at {self.zone}")
            self.logger.warning(f"   Violations: {violations}")
            self.deny_entry(violations)
            self._log_entry(detection_result, granted=False)
            return False
        else:
            # No workers detected - keep gate closed
            self.close_gate()
            return False
    
    def open_gate(self, duration_seconds: int = 5):
        """
        Open gate for specified duration
        
        Args:
            duration_seconds: How long to keep gate open
        """
        self.gate_open = True
        self.mqtt.control_gate('open')
        
        # Also trigger green LED indicator
        self.mqtt.set_led_status('green', 'solid')
        
        self.logger.info(f"🚪 Gate opened at {self.zone} for {duration_seconds}s")
        
        # Publish gate event
        self.mqtt.publish(f'worksafe/gates/{self.zone}', {
            'action': 'open',
            'duration': duration_seconds,
            'timestamp': datetime.now().isoformat()
        })
    
    def close_gate(self):
        """Close the gate"""
        self.gate_open = False
        self.mqtt.control_gate('close')
        
        self.logger.info(f"🚪 Gate closed at {self.zone}")
        
        self.mqtt.publish(f'worksafe/gates/{self.zone}', {
            'action': 'close',
            'timestamp': datetime.now().isoformat()
        })
    
    def deny_entry(self, violations: list):
        """
        Explicitly deny entry and trigger alerts
        
        Args:
            violations: List of PPE violations detected
        """
        self.close_gate()
        
        # Trigger amber warning LED
        self.mqtt.set_led_status('amber', 'flash')
        
        # Display violation message
        self.mqtt.publish(f'worksafe/gates/{self.zone}/display', {
            'message': 'ENTRY DENIED - PPE Required',
            'violations': violations,
            'timestamp': datetime.now().isoformat()
        })
        
        self.logger.warning(f"🚫 Entry denied at {self.zone}: {violations}")
    
    def enable_manual_override(self, enabled: bool, authorized_by: str = None):
        """
        Enable/disable manual override
        
        Args:
            enabled: True to allow manual gate control
            authorized_by: Name of supervisor authorizing override
        """
        self.manual_override = enabled
        
        if enabled:
            self.logger.warning(f"⚠️ Manual override ENABLED at {self.zone} by {authorized_by}")
        else:
            self.logger.info(f"✅ Manual override DISABLED at {self.zone}")
        
        self.mqtt.publish(f'worksafe/gates/{self.zone}/override', {
            'enabled': enabled,
            'authorized_by': authorized_by,
            'timestamp': datetime.now().isoformat()
        })
    
    def _log_entry(self, detection_result: dict, granted: bool):
        """Log entry attempt for audit trail"""
        log_entry = {
            'timestamp': datetime.now(),
            'zone': self.zone,
            'granted': granted,
            'worker_count': detection_result.get('total_workers', 0),
            'violations': detection_result.get('violations', []),
            'compliant_count': detection_result.get('compliant_workers', 0)
        }
        
        self.entry_log.append(log_entry)
        
        # Keep last 1000 entries
        if len(self.entry_log) > 1000:
            self.entry_log = self.entry_log[-1000:]
    
    def get_entry_log(self, limit: int = 100) -> list:
        """Get recent entry log"""
        return self.entry_log[-limit:]
    
    def get_entry_stats(self) -> dict:
        """Get entry statistics"""
        total = len(self.entry_log)
        granted = len([e for e in self.entry_log if e['granted']])
        denied = total - granted
        
        return {
            'total_attempts': total,
            'granted': granted,
            'denied': denied,
            'denial_rate': (denied / total * 100) if total > 0 else 0
        }


class MultiZoneGateManager:
    """Manage multiple gates across different zones"""
    
    def __init__(self, zones: list, mqtt_broker: str = 'localhost'):
        self.gates = {
            zone: GateController(zone=zone, mqtt_broker=mqtt_broker)
            for zone in zones
        }
        self.logger = logging.getLogger(__name__)
    
    def control_zone_gate(self, zone: str, detection_result: dict) -> bool:
        """Control gate for specific zone"""
        if zone not in self.gates:
            self.logger.error(f"Unknown zone: {zone}")
            return False
        
        return self.gates[zone].check_and_control(detection_result)
    
    def emergency_open_all(self):
        """Emergency: Open all gates (fire alarm, etc.)"""
        self.logger.warning("🚨 EMERGENCY: Opening all gates")
        for zone, gate in self.gates.items():
            gate.enable_manual_override(True, authorized_by='EMERGENCY_SYSTEM')
            gate.open_gate(duration_seconds=300)  # 5 minutes
    
    def get_all_stats(self) -> dict:
        """Get statistics from all zones"""
        return {
            zone: gate.get_entry_stats()
            for zone, gate in self.gates.items()
        }
