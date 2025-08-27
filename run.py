#!/usr/bin/env python3
"""
Pendulum Simulation Tutor - Python Flask Version
Run this script to start the server
"""

from app import app
import os

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    print("Starting Pendulum Simulation Tutor...")
    print("Open your browser and go to: http://localhost:5000")
    print("Press Ctrl+C to stop the server")
    
    app.run(debug=True, host='0.0.0.0', port=5000)