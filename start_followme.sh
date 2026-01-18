#!/bin/bash
# Simple Follow-Me System Launch Script
# This script launches all ROS 2 nodes for testing in simulation mode

echo "================================================"
echo "Follow-Me System - Starting All Components"
echo "================================================"
echo ""

# Check if ROS 2 workspace is sourced
if [ ! -f "install/setup.bash" ]; then
    echo "ERROR: Run this script from ~/ros2_followme_ws directory"
    exit 1
fi

# Source the workspace
source /opt/ros/humble/setup.bash
source install/setup.bash

echo "✓ ROS 2 workspace sourced"
echo ""

# Kill any existing instances
pkill -f "MicroXRCEAgent" 2>/dev/null
pkill -f "detector_node" 2>/dev/null
pkill -f "followme_node" 2>/dev/null
pkill -f "object_selector_gui" 2>/dev/null
sleep 1

echo "Starting components..."
echo ""

# Function to launch in background with logging
launch_component() {
    local name=$1
    local command=$2
    local logfile="/tmp/followme_${name}.log"

    echo "[$name] Starting..."
    $command > "$logfile" 2>&1 &
    local pid=$!
    echo "[$name] PID: $pid, Log: $logfile"
    sleep 2
}

# 1. MicroXRCE-DDS Agent
if command -v MicroXRCEAgent &> /dev/null; then
    launch_component "bridge" "MicroXRCEAgent udp4 -p 8888"
else
    echo "[bridge] WARNING: MicroXRCEAgent not found"
    echo "Install with: sudo apt install ros-humble-micro-xrce-dds-agent"
    echo ""
fi

# 2. YOLO Detector (simulation mode)
launch_component "detector" "ros2 run yolo_detector detector_node"

# 3. Object Selector GUI
launch_component "gui" "ros2 run yolo_detector object_selector_gui"

# 4. Follow-Me Controller
launch_component "controller" "ros2 run followme_controller followme_node --ros-args --params-file src/followme_controller/config/followme_params.yaml"

echo ""
echo "================================================"
echo "✓ All components started!"
echo "================================================"
echo ""
echo "Logs are in /tmp/followme_*.log"
echo ""
echo "To monitor:"
echo "  tail -f /tmp/followme_detector.log"
echo "  tail -f /tmp/followme_controller.log"
echo ""
echo "Next steps:"
echo "  1. Wait for detector to initialize (check GUI window)"
echo "  2. In PX4 terminal (pxh>), run:"
echo "     pxh> commander takeoff"
echo "     pxh> commander mode offboard"
echo ""
echo "To stop all components:"
echo "  pkill -f 'MicroXRCEAgent|detector_node|followme_node|object_selector'"
echo ""
echo "Press Ctrl+C to exit (components will keep running in background)"
echo ""

# Keep script running to show status
echo "Monitoring component status (press Ctrl+C to exit)..."
echo ""

while true; do
    sleep 5

    # Check if processes are still running
    bridge_running=$(pgrep -f "MicroXRCEAgent" | wc -l)
    detector_running=$(pgrep -f "detector_node" | wc -l)
    controller_running=$(pgrep -f "followme_node" | wc -l)
    gui_running=$(pgrep -f "object_selector_gui" | wc -l)

    echo "[$(date +%H:%M:%S)] Bridge:$bridge_running Detector:$detector_running Controller:$controller_running GUI:$gui_running"

    # If critical components died, warn
    if [ $detector_running -eq 0 ] || [ $controller_running -eq 0 ]; then
        echo "WARNING: Critical component stopped! Check logs in /tmp/followme_*.log"
    fi
done
