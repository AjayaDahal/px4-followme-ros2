#!/bin/bash
# Stream Gazebo camera to QGroundControl via GStreamer

echo "Streaming camera from ROS 2 to QGroundControl..."
echo "Make sure QGroundControl is configured to receive video on UDP port 5600"
echo ""

# Check if gstreamer is installed
if ! command -v gst-launch-1.0 &> /dev/null; then
    echo "GStreamer not installed. Install with:"
    echo "sudo apt-get install gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly"
    exit 1
fi

# Source ROS 2
source /opt/ros/humble/setup.bash
source ~/ros2_followme_ws/install/setup.bash

# Stream using ros2_v4l2_camera or image_transport with gstreamer
echo "Starting video stream pipeline..."
echo "QGC should be configured for UDP video on port 5600"
echo ""

# Use image_transport to convert ROS image to video stream
ros2 run image_transport republish raw compressed --ros-args \
  -r in:=/oak_d/rgb/image_raw \
  -r out/compressed:=/camera/compressed &

sleep 2

# Stream compressed image via GStreamer to QGC
gst-launch-1.0 -v \
  udpsrc port=5600 ! \
  application/x-rtp,encoding-name=H264,payload=96 ! \
  rtph264depay ! \
  avdec_h264 ! \
  videoconvert ! \
  autovideosink

echo ""
echo "Video streaming to QGroundControl on UDP port 5600"
echo "In QGC: Settings > General > Video > Enable UDP video stream"
