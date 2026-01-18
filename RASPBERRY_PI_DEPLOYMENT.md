# Raspberry Pi Hardware Deployment Guide

Complete guide to deploy the follow-me system on Raspberry Pi with OAK-D camera and real PX4 drone.

## Hardware Requirements

### Essential Components
- **Raspberry Pi 4 (4GB+ RAM) or Pi 5** - Main companion computer
- **OAK-D Camera** - Depth + RGB camera (USB 3.0)
- **PX4 Flight Controller** - Any PX4-compatible FC (Pixhawk, Cube, etc.)
- **Drone Frame** - Compatible with your flight controller
- **Telemetry Radio** or **USB/UART cable** for Pi ↔ FC connection
- **Power Supply** - 5V for Pi (separate from drone battery or voltage regulator)
- **MicroSD Card** - 64GB+ for Pi OS and ROS 2

### Optional
- WiFi/4G module for remote monitoring
- External cooling for Pi (heatsink/fan)
- External USB hub if using multiple devices

## Software Setup on Raspberry Pi

### 1. Install Ubuntu Server 22.04 on Pi
```bash
# Download Ubuntu Server 22.04 for Raspberry Pi
# Flash to SD card using Raspberry Pi Imager
# Boot Pi and SSH in

# Update system
sudo apt update && sudo apt upgrade -y

# Install essential tools
sudo apt install -y git curl wget build-essential
```

### 2. Install ROS 2 Humble on Pi
```bash
# Add ROS 2 repository
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null

# Install ROS 2 Humble base
sudo apt update
sudo apt install -y ros-humble-ros-base python3-colcon-common-extensions

# Install additional ROS 2 packages
sudo apt install -y ros-humble-cv-bridge ros-humble-vision-msgs ros-humble-image-transport

# Source ROS 2
echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

### 3. Install OAK-D Dependencies
```bash
# Install DepthAI (OAK-D SDK)
sudo apt install -y python3-pip
pip3 install depthai opencv-python numpy

# Test OAK-D connection
python3 -c "import depthai as dai; print('DepthAI version:', dai.__version__)"
```

### 4. Install Python Dependencies
```bash
pip3 install ultralytics  # YOLOv8
pip3 install numpy opencv-python
```

### 5. Install MAVLink and PX4 Communication
```bash
# Install MAVSDK or pymavlink
pip3 install pymavlink

# Or use ROS 2 PX4 integration
sudo apt install -y ros-humble-px4-msgs

# For MicroXRCE-DDS (PX4 native ROS 2)
sudo apt install -y ros-humble-micro-xrce-dds-agent
```

## Code Modifications for Hardware

### 1. Replace Gazebo Camera with OAK-D Camera

Create new file: `~/ros2_followme_ws/src/yolo_detector/yolo_detector/oakd_camera_node.py`

```python
#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo
from cv_bridge import CvBridge
import depthai as dai
import numpy as np
import cv2

class OakDCameraNode(Node):
    """Publishes RGB and depth images from OAK-D camera"""
    
    def __init__(self):
        super().__init__('oakd_camera_node')
        
        # Publishers
        self.rgb_pub = self.create_publisher(Image, '/oak_d/rgb/image_raw', 10)
        self.depth_pub = self.create_publisher(Image, '/oak_d/depth/image_raw', 10)
        self.rgb_info_pub = self.create_publisher(CameraInfo, '/oak_d/rgb/camera_info', 10)
        
        # CV Bridge
        self.bridge = CvBridge()
        
        # Create DepthAI pipeline
        self.pipeline = dai.Pipeline()
        
        # RGB Camera
        cam_rgb = self.pipeline.create(dai.node.ColorCamera)
        cam_rgb.setPreviewSize(1280, 800)
        cam_rgb.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
        cam_rgb.setInterleaved(False)
        cam_rgb.setFps(30)
        
        # Depth
        mono_left = self.pipeline.create(dai.node.MonoCamera)
        mono_right = self.pipeline.create(dai.node.MonoCamera)
        stereo = self.pipeline.create(dai.node.StereoDepth)
        
        mono_left.setResolution(dai.MonoCameraProperties.SensorResolution.THE_400_P)
        mono_right.setResolution(dai.MonoCameraProperties.SensorResolution.THE_400_P)
        mono_left.setBoardSocket(dai.CameraBoardSocket.LEFT)
        mono_right.setBoardSocket(dai.CameraBoardSocket.RIGHT)
        
        stereo.setDefaultProfilePreset(dai.node.StereoDepth.PresetMode.HIGH_DENSITY)
        stereo.setDepthAlign(dai.CameraBoardSocket.RGB)
        
        # Link nodes
        mono_left.out.link(stereo.left)
        mono_right.out.link(stereo.right)
        
        # Output streams
        xout_rgb = self.pipeline.create(dai.node.XLinkOut)
        xout_depth = self.pipeline.create(dai.node.XLinkOut)
        xout_rgb.setStreamName("rgb")
        xout_depth.setStreamName("depth")
        
        cam_rgb.preview.link(xout_rgb.input)
        stereo.depth.link(xout_depth.input)
        
        # Start pipeline
        self.device = dai.Device(self.pipeline)
        self.rgb_queue = self.device.getOutputQueue(name="rgb", maxSize=4, blocking=False)
        self.depth_queue = self.device.getOutputQueue(name="depth", maxSize=4, blocking=False)
        
        # Timer to publish
        self.timer = self.create_timer(0.033, self.publish_frames)  # 30 Hz
        
        self.get_logger().info('OAK-D Camera Node started')
    
    def publish_frames(self):
        """Publish RGB and depth frames"""
        # Get RGB frame
        rgb_frame = self.rgb_queue.tryGet()
        if rgb_frame is not None:
            rgb_img = rgb_frame.getCvFrame()
            rgb_msg = self.bridge.cv2_to_imgmsg(rgb_img, encoding='bgr8')
            rgb_msg.header.stamp = self.get_clock().now().to_msg()
            rgb_msg.header.frame_id = 'oak_d_rgb_optical_frame'
            self.rgb_pub.publish(rgb_msg)
        
        # Get depth frame
        depth_frame = self.depth_queue.tryGet()
        if depth_frame is not None:
            depth_img = depth_frame.getFrame()
            # Convert to meters (OAK-D outputs millimeters)
            depth_img = depth_img.astype(np.float32) / 1000.0
            depth_msg = self.bridge.cv2_to_imgmsg(depth_img, encoding='32FC1')
            depth_msg.header.stamp = self.get_clock().now().to_msg()
            depth_msg.header.frame_id = 'oak_d_depth_optical_frame'
            self.depth_pub.publish(depth_msg)

def main(args=None):
    rclpy.init(args=args)
    node = OakDCameraNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
```

Add to `setup.py`:
```python
'oakd_camera_node = yolo_detector.oakd_camera_node:main',
```

### 2. Modify Detector for Real Hardware

Update `detector_node.py` - remove simulation mode checks since you'll have real camera.

### 3. Update Controller for Serial MAVLink Connection

Modify `followme_node.py` to connect via serial instead of uXRCE-DDS:

```python
# Add at top of file
from pymavlink import mavutil

# In __init__:
self.mavlink_connection = mavutil.mavlink_connection('/dev/ttyACM0', baud=57600)
# Or for telemetry: '/dev/ttyUSB0' or 'udp:127.0.0.1:14550'
```

## Physical Connections

### Pi to Flight Controller
**Option 1: USB Serial**
- Connect FC USB port to Pi USB port
- Device appears as `/dev/ttyACM0` or `/dev/ttyUSB0`

**Option 2: UART/Telemetry**
- Connect TELEM2 port on FC to Pi GPIO UART
- Pi GPIO 14 (TX) → FC RX
- Pi GPIO 15 (RX) → FC TX
- Common GND
- Device: `/dev/ttyAMA0` or `/dev/serial0`

**Option 3: WiFi/Ethernet**
- Use WiFi telemetry module
- Connect via UDP: `udp:FC_IP:14550`

### OAK-D to Pi
- Connect OAK-D via USB 3.0 (blue port on Pi 4/5)
- Ensure sufficient power supply (OAK-D draws ~2.5W)

### Power Setup
- **Separate power for Pi** - Use voltage regulator from drone battery (12V/5V)
- **Ensure 5V 3A+ supply** for Pi + OAK-D
- Add capacitors for stable power

## Deploy Code to Pi

### Transfer Workspace
```bash
# On your development machine
cd ~/ros2_followme_ws
tar -czf ros2_followme_ws.tar.gz src/

# Copy to Pi
scp ros2_followme_ws.tar.gz pi@192.168.1.X:~/

# On Pi
cd ~
tar -xzf ros2_followme_ws.tar.gz
mv src ros2_followme_ws/
cd ros2_followme_ws
```

### Build on Pi
```bash
cd ~/ros2_followme_ws
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
```

## Launch on Pi

Create launch file: `~/ros2_followme_ws/pi_launch.sh`

```bash
#!/bin/bash
# Launch follow-me system on Raspberry Pi

source /opt/ros/humble/setup.bash
source ~/ros2_followme_ws/install/setup.bash

# Start OAK-D camera node
ros2 run yolo_detector oakd_camera_node &
sleep 3

# Start YOLO detector
ros2 run yolo_detector detector_node &
sleep 2

# Start follow-me controller
ros2 run followme_controller followme_node &

echo "Follow-Me system started!"
echo "Logs in /tmp/followme_*.log"

# Keep running
wait
```

```bash
chmod +x ~/ros2_followme_ws/pi_launch.sh
```

## Performance Optimization

### 1. Reduce CPU Usage
```python
# In detector_node.py, reduce YOLO model size
self.model = YOLO('yolov8n.pt')  # Use nano model
# Or even smaller:
# self.model = YOLO('yolov5n.pt')

# Reduce inference resolution
results = self.model(rgb_image_resized, imgsz=416)  # Instead of 640
```

### 2. Enable Hardware Acceleration
```bash
# Install OpenCV with NEON optimization (ARM)
pip3 uninstall opencv-python
pip3 install opencv-python-headless

# Use TFLite or ONNX Runtime for YOLO
pip3 install onnxruntime
```

### 3. Limit Frame Rate
```python
# In oakd_camera_node.py
cam_rgb.setFps(15)  # Reduce from 30 to 15 Hz
```

### 4. Power Management
```bash
# Disable desktop environment
sudo systemctl set-default multi-user.target

# Disable unused services
sudo systemctl disable bluetooth
sudo systemctl disable avahi-daemon
```

## Testing Procedure

### Ground Testing
1. **Power on** Pi and wait for boot
2. **SSH** into Pi: `ssh pi@192.168.1.X`
3. **Run launch script**: `~/ros2_followme_ws/pi_launch.sh`
4. **Check camera**: `ros2 topic hz /oak_d/rgb/image_raw`
5. **Check detection**: `ros2 topic echo /yolo/target_position`
6. **Test without props** - verify motors don't spin unexpectedly

### Flight Testing
1. **Safety pilot ready** with RC transmitter
2. **Arm** via RC or ground station
3. **Takeoff** manually to hover
4. **Switch to offboard mode** - drone should follow detected person
5. **RC override** ready at all times
6. **Test lost target** - hide person, verify hover behavior
7. **Land** manually or via controller

## Safety Considerations

### Hardware Safety
- ⚠️ **Secure mounting** - Use vibration dampening for Pi and camera
- ⚠️ **Protect from props** - Mount away from propellers
- ⚠️ **Weatherproofing** - Protect electronics from moisture
- ⚠️ **Emergency stop** - Always have RC failsafe configured
- ⚠️ **Battery monitoring** - Implement low battery return-to-home

### Software Safety
```python
# Add to followme_node.py:
- Geofencing (max distance from home)
- Altitude limits
- Velocity limits
- Lost comms timeout
- Battery level checks
- GPS fence
```

### Testing Checklist
- [ ] Camera functioning on bench
- [ ] YOLO detecting people reliably
- [ ] Controller generating valid setpoints
- [ ] MAVLink communication working
- [ ] RC override functional
- [ ] Failsafe triggers properly
- [ ] Performance acceptable (no lag)
- [ ] Power supply stable
- [ ] Cooling adequate
- [ ] No interference with flight controller

## Troubleshooting

### OAK-D Not Detected
```bash
lsusb  # Should show Movidius device
sudo dmesg | grep usb  # Check for errors
```

### No MAVLink Connection
```bash
ls /dev/tty*  # Find device name
sudo chmod 666 /dev/ttyACM0  # Fix permissions
```

### Low Performance
```bash
htop  # Check CPU usage
vcgencmd measure_temp  # Check Pi temperature
# Add cooling if temp > 70°C
```

### YOLO Model Too Slow
```bash
# Convert to ONNX and quantize
yolo export model=yolov8n.pt format=onnx simplify=True
# Then use onnxruntime for inference
```

## Auto-Start on Boot

Create systemd service: `/etc/systemd/system/followme.service`

```ini
[Unit]
Description=Follow-Me Drone System
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/ros2_followme_ws
ExecStart=/home/pi/ros2_followme_ws/pi_launch.sh
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable followme.service
sudo systemctl start followme.service
```

## Next Steps

1. **Test in simulation first** - Validate all changes work
2. **Bench test on Pi** - Run system without flight
3. **Ground test with props off** - Verify commands generation
4. **Tethered flight test** - Short flights with safety line
5. **Open flight test** - Full system validation
6. **Iterative tuning** - Adjust parameters based on performance

## Additional Resources

- OAK-D Docs: https://docs.luxonis.com/
- PX4 Companion Computer: https://docs.px4.io/main/en/companion_computer/
- ROS 2 on Pi: https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debians.html
- MAVSDK Python: https://mavsdk.mavlink.io/main/en/python/

---

**Hardware deployment is complete when:**
✅ Pi boots and starts ROS 2 automatically
✅ OAK-D streams camera data reliably  
✅ YOLO detects people in real-time
✅ Controller generates valid trajectory setpoints
✅ Drone responds correctly in offboard mode
✅ All safety systems functional
