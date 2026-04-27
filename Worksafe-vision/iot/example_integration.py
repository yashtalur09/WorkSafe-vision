"""
Example integration of IoT module into WorkSafe Vision Flask app.

This demonstrates how to enable hardware alerts, gate control, and 
environmental monitoring in your existing application.
"""

from flask import Flask, jsonify, request
from Worksafe-vision.iot import (
    AlertSystem,
    GateController,
    EnvironmentalMonitor,
    get_mqtt_bridge
)
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app (you already have this)
app = Flask(__name__)

# ============================================================================
# IoT INITIALIZATION
# ============================================================================

# Configuration
MQTT_BROKER = 'localhost'  # Change to your MQTT broker IP
ENABLE_IOT = True  # Set to False to disable IoT features

# Initialize IoT systems
if ENABLE_IOT:
    try:
        logger.info("🔌 Initializing IoT systems...")
        
        # Alert system (buzzers, LEDs)
        alert_system = AlertSystem(mqtt_broker=MQTT_BROKER)
        
        # Gate controller (main entrance)
        gate_controller = GateController(zone='main_entrance', mqtt_broker=MQTT_BROKER)
        
        # Environmental monitoring
        env_monitor = EnvironmentalMonitor(mqtt_broker=MQTT_BROKER)
        
        logger.info("✅ IoT systems initialized successfully")
    except Exception as e:
        logger.error(f"❌ IoT initialization failed: {e}")
        ENABLE_IOT = False
        alert_system = None
        gate_controller = None
        env_monitor = None
else:
    alert_system = None
    gate_controller = None
    env_monitor = None


# ============================================================================
# EXAMPLE: INTEGRATE WITH EXISTING DETECTION ROUTE
# ============================================================================

@app.route('/api/detect', methods=['POST'])
def detect():
    """
    Your existing detection endpoint, now with IoT integration
    """
    # ... your existing detection code here ...
    # For example:
    # results = run_detection(image)
    
    # Simulated detection results for demonstration
    results = {
        'workers': [
            {
                'id': 'worker_001',
                'severity': 'critical',
                'violations': ['NO-Hardhat', 'NO-Safety Vest']
            },
            {
                'id': 'worker_002',
                'severity': 'warning',
                'violations': ['NO-Mask']
            }
        ],
        'total_workers': 2,
        'compliant_workers': 0,
        'violations': ['NO-Hardhat', 'NO-Safety Vest', 'NO-Mask']
    }
    
    # ========================================================================
    # IoT INTEGRATION: Trigger hardware alerts based on detections
    # ========================================================================
    if ENABLE_IOT and alert_system:
        for worker in results['workers']:
            severity = worker.get('severity', 'safe')
            
            # Trigger alert for each worker with violations
            if severity in ['warning', 'critical']:
                try:
                    alert_system.trigger_alert(
                        severity=severity,
                        worker_id=worker['id'],
                        violations=worker.get('violations', []),
                        zone='detection_area'
                    )
                    logger.info(f"🚨 Alert triggered for {worker['id']}: {severity}")
                except Exception as e:
                    logger.error(f"Alert failed: {e}")
    
    return jsonify(results)


# ============================================================================
# EXAMPLE: GATE CONTROL ENDPOINT
# ============================================================================

@app.route('/api/gate/check', methods=['POST'])
def gate_check():
    """
    Check PPE compliance and control gate.
    Call this endpoint with detection results from gate camera.
    """
    if not ENABLE_IOT or not gate_controller:
        return jsonify({'error': 'Gate control not enabled'}), 503
    
    # Get detection results from request
    detection_data = request.get_json()
    
    # Control gate based on compliance
    try:
        allowed = gate_controller.check_and_control(detection_data)
        
        response = {
            'gate_opened': allowed,
            'violations': detection_data.get('violations', []),
            'message': 'Entry granted' if allowed else 'Entry denied - PPE required'
        }
        
        return jsonify(response)
    
    except Exception as e:
        logger.error(f"Gate control error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/gate/override', methods=['POST'])
def gate_override():
    """
    Manual override for gate (supervisor authorization)
    """
    if not ENABLE_IOT or not gate_controller:
        return jsonify({'error': 'Gate control not enabled'}), 503
    
    data = request.get_json()
    enabled = data.get('enabled', False)
    authorized_by = data.get('authorized_by', 'unknown')
    
    try:
        gate_controller.enable_manual_override(enabled, authorized_by)
        return jsonify({
            'success': True,
            'override_enabled': enabled,
            'authorized_by': authorized_by
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# EXAMPLE: ENVIRONMENTAL DATA ENDPOINTS
# ============================================================================

@app.route('/api/environment/<zone>', methods=['GET'])
def get_environment(zone):
    """
    Get current environmental conditions for a zone
    """
    if not ENABLE_IOT or not env_monitor:
        return jsonify({'error': 'Environmental monitoring not enabled'}), 503
    
    try:
        conditions = env_monitor.get_current_conditions(zone)
        return jsonify(conditions)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/environment/<zone>/history', methods=['GET'])
def get_environment_history(zone):
    """
    Get historical environmental data
    """
    if not ENABLE_IOT or not env_monitor:
        return jsonify({'error': 'Environmental monitoring not enabled'}), 503
    
    hours = request.args.get('hours', default=1, type=int)
    metric = request.args.get('metric', default='temperature', type=str)
    
    try:
        history = env_monitor.get_historical_data(zone, metric, hours)
        return jsonify(history)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/environment/<zone>/summary', methods=['GET'])
def get_environment_summary(zone):
    """
    Get comprehensive environmental summary
    """
    if not ENABLE_IOT or not env_monitor:
        return jsonify({'error': 'Environmental monitoring not enabled'}), 503
    
    try:
        summary = env_monitor.get_zone_summary(zone)
        return jsonify(summary)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# EXAMPLE: ALERT CONTROL ENDPOINTS
# ============================================================================

@app.route('/api/alerts/clear', methods=['POST'])
def clear_alerts():
    """
    Clear all active alerts (turn off buzzers, reset LEDs)
    """
    if not ENABLE_IOT or not alert_system:
        return jsonify({'error': 'Alert system not enabled'}), 503
    
    data = request.get_json() or {}
    zone = data.get('zone', None)
    
    try:
        alert_system.clear_alerts(zone)
        return jsonify({'success': True, 'message': 'Alerts cleared'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/alerts/test', methods=['POST'])
def test_alert():
    """
    Test alert system (for setup/debugging)
    """
    if not ENABLE_IOT or not alert_system:
        return jsonify({'error': 'Alert system not enabled'}), 503
    
    data = request.get_json() or {}
    severity = data.get('severity', 'warning')
    
    try:
        alert_system.trigger_alert(
            severity=severity,
            worker_id='test_worker',
            violations=['test_violation'],
            zone='test_zone'
        )
        return jsonify({'success': True, 'message': f'{severity} alert triggered'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# IoT STATUS ENDPOINT
# ============================================================================

@app.route('/api/iot/status', methods=['GET'])
def iot_status():
    """
    Get status of all IoT systems
    """
    status = {
        'iot_enabled': ENABLE_IOT,
        'mqtt_broker': MQTT_BROKER,
        'systems': {
            'alert_system': alert_system is not None,
            'gate_controller': gate_controller is not None,
            'environmental_monitor': env_monitor is not None
        }
    }
    
    # Add connection status if available
    if ENABLE_IOT:
        try:
            mqtt = get_mqtt_bridge(MQTT_BROKER)
            status['mqtt_connected'] = mqtt.connected
        except:
            status['mqtt_connected'] = False
    
    return jsonify(status)


# ============================================================================
# RUN APPLICATION
# ============================================================================

if __name__ == '__main__':
    logger.info("🚀 Starting WorkSafe Vision with IoT integration...")
    logger.info(f"   IoT Enabled: {ENABLE_IOT}")
    logger.info(f"   MQTT Broker: {MQTT_BROKER}")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
