#!/usr/bin/env python3
"""
Launch script for WorkSafe Vision
"""
import sys
import os

# Ensure the Worksafe-vision package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "Worksafe-vision"))
os.chdir(os.path.dirname(__file__))

# Import and create the app
from app import create_app

app = create_app()

if __name__ == "__main__":
    print("=" * 60)
    print("WorkSafe Vision - AI Safety Monitoring System")
    print("=" * 60)
    print("Starting Flask server...")
    print("Access the application at:")
    print("  - Image detection: http://localhost:5000/image")
    print("  - Video detection: http://localhost:5000/video")
    print("  - Live detection:  http://localhost:5000/live")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
