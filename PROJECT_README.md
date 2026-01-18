# PX4 Follow-Me System - ROS 2 Implementation

Complete ROS 2 workspace for autonomous drone follow-me functionality using YOLO object detection and PX4 offboard control.

## 🚀 Features

- **Real-time Object Detection**: YOLOv8 integration for person/object tracking
- **3D Position Estimation**: Combines RGB detection with depth camera data
- **Offboard Control**: Direct trajectory setpoints to PX4 via uXRCE-DDS/MAVLink
- **Interactive GUI**: Click-to-select target objects from camera feed
- **Simulation Ready**: Full Gazebo Classic integration with OAK-D camera model
- **Hardware Ready**: Raspberry Pi + OAK-D deployment guide included

## 📋 System Requirements

- **OS**: Ubuntu 22.04
- **ROS 2**: Humble Hawksbill
- **PX4**: v1.14+ with iris_oak_d airframe
- **Python**: 3.10+
- **Dependencies**: OpenCV, NumPy 1.x, cv_bridge, ultralytics (YOLO)

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐     ┌─────────┐
│ OAK-D Camera│────▶│ YOLO Detector│────▶│ Follow-Me       │────▶│   PX4   │
│ (Gazebo/HW) │     │     Node     │     │   Controller    │     │Offboard │
└─────────────┘     └──────────────┘     └─────────────────┘     └─────────┘
                           │                                           │
                           ▼                                           │
                    ┌──────────────┐                                  │
                    │ Object       │                                  │
                    │ Selector GUI │                                  │
                    └──────────────┘                                  │
                                                                       │
                    ┌──────────────────────────────────────────────────┘
                    │
                    ▼
             ┌──────────────┐
             │ MicroXRCE    │
             │ DDS Agent    │
             └──────────────┘
```

## 📦 Package Structure

```
ros2_followme_ws/
├── src/
│   ├── yolo_detector/          # Object detection package
│   │   ├── detector_node.py    # YOLO inference + depth fusion
│   │   └── object_selector_gui.py  # Interactive selection
│   ├── followme_controller/    # Control package
│   │   ├── followme_node.py    # Offboard trajectory control
│   │   └── config/followme_params.yaml
│   └── px4_msgs/               # PX4 message definitions (external)
├── start_followme.sh           # Launch all nodes
├── stream_to_qgc.sh            # QGroundControl video streaming
└── Documentation...
```

## 🔧 Installation

### 1. Clone PX4 Fork with iris_oak_d Model
```bash
git clone https://github.com/AjayaDahal/PX4-Autopilot.git
cd PX4-Autopilot
git checkout feature/iris-oakd-followme
bash Tools/setup/ubuntu.sh
```

### 2. Clone This Workspace
```bash
git clone https://github.com/YOUR_USERNAME/ros2_followme_ws.git
cd ros2_followme_ws
```

### 3. Install Dependencies
```bash
# ROS 2 dependencies
sudo apt install -y ros-humble-cv-bridge ros-humble-vision-msgs \
    ros-humble-image-transport ros-humble-gazebo-ros-pkgs

# Python dependencies
pip3 install "numpy<2" ultralytics opencv-python

# PX4 messages
cd src/
git clone https://github.com/PX4/px4_msgs.git -b release/1.14
cd ..
```

### 4. Build Workspace
```bash
colcon build
source install/setup.bash
```

## 🎮 Quick Start (Simulation)

### Terminal 1: Start PX4 SITL + Gazebo
```bash
cd ~/PX4-Autopilot
make px4_sitl gazebo-classic_iris_oak_d
```

### Terminal 2: Launch Follow-Me System
```bash
cd ~/ros2_followme_ws
source install/setup.bash
./start_followme.sh
```

### Terminal 3: PX4 Commander
```bash
# Takeoff in offboard mode
commander takeoff
commander mode offboard

# Land
commander land
```

### Interact with GUI
- **Click** on detected person to select target
- **'c'** key to clear selection
- **'q'** key to quit

## 📡 ROS 2 Topics

### Published by System
- `/yolo/detections` (vision_msgs/Detection2DArray) - All detected objects
- `/yolo/target_position` (geometry_msgs/PointStamped) - Selected target 3D position
- `/yolo/debug_image` (sensor_msgs/Image) - Annotated camera view

### Subscribed
- `/oak_d/rgb/image_raw` (sensor_msgs/Image) - RGB camera feed
- `/oak_d/depth/image_raw` (sensor_msgs/Image) - Depth camera feed
- `/fmu/out/vehicle_local_position` (px4_msgs/VehicleLocalPosition) - Drone position

### Published to PX4
- `/fmu/in/offboard_control_mode` (px4_msgs/OffboardControlMode)
- `/fmu/in/trajectory_setpoint` (px4_msgs/TrajectorySetpoint)
- `/fmu/in/vehicle_command` (px4_msgs/VehicleCommand)

## 🎯 Configuration

Edit [config/followme_params.yaml](src/followme_controller/config/followme_params.yaml):

```yaml
follow_distance: 3.0      # Stay 3m behind target
follow_height: 2.0        # Maintain 2m altitude
max_speed: 2.0           # Max horizontal velocity
timeout: 5.0             # Lost target timeout
```

## 🛠️ Hardware Deployment

See [RASPBERRY_PI_DEPLOYMENT.md](RASPBERRY_PI_DEPLOYMENT.md) for complete guide:
- Raspberry Pi 4/5 setup with ROS 2
- OAK-D camera integration (DepthAI)
- Serial/UART connection to PX4
- Performance optimization for ARM
- Safety considerations

## 📚 Documentation

- [TESTING_GUIDE.md](TESTING_GUIDE.md) - Step-by-step testing procedures
- [QUICK_REFERENCE.md](QUICK_REFERENCE.md) - Command cheatsheet
- [RASPBERRY_PI_DEPLOYMENT.md](RASPBERRY_PI_DEPLOYMENT.md) - Hardware deployment

## 🐛 Troubleshooting

### Camera topics not publishing
```bash
# Check Gazebo plugins
ros2 topic list | grep oak_d

# Verify ROS 2 Gazebo packages installed
apt list --installed | grep gazebo-ros
```

### NumPy compatibility error
```bash
pip3 install "numpy<2" --upgrade
```

### Detector shows black screen
```bash
# Test camera directly
ros2 run rqt_image_view rqt_image_view /oak_d/rgb/image_raw

# Check detector logs
tail -f /tmp/followme_detector.log
```

### PX4 connection issues
```bash
# Verify MicroXRCE agent running
ps aux | grep MicroXRCEAgent

# Check PX4 topics visible
ros2 topic list | grep fmu
```

## 🤝 Contributing

Contributions welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes with clear commit messages
4. Test in simulation and/or hardware
5. Submit a pull request

## 📄 License

This project follows the same license as PX4-Autopilot (BSD 3-Clause).

## 🙏 Acknowledgments

- **PX4 Autopilot**: Core flight stack
- **DepthAI/Luxonis**: OAK-D camera platform
- **Ultralytics**: YOLOv8 object detection
- **ROS 2**: Middleware and tools

## 📞 Support

For issues or questions:
- Open an issue on GitHub
- Check PX4 docs: https://docs.px4.io
- ROS 2 forums: https://discourse.ros.org

---

**Status**: Simulation tested ✅ | Hardware testing in progress 🚧
