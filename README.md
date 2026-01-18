# ROS 2 Follow-Me Workspace

This workspace contains the ROS 2 packages for the PX4 Follow-Me vision system.

## Packages

### 1. yolo_detector
YOLO-based person detection and 3D localization using RGB and depth cameras.

**Nodes:**
- `detector_node` - Main YOLO detection node

**Topics:**
- Subscribes: `/oak_d/rgb/image_raw`, `/oak_d/depth/image_raw`
- Publishes: `/yolo/target_position`, `/yolo/debug_image`, `/yolo/detection_status`

### 2. followme_controller
Offboard controller for autonomous follow-me behavior.

**Nodes:**
- `followme_node` - Main offboard control node

**Topics:**
- Subscribes: `/yolo/target_position`, `/fmu/out/*`
- Publishes: `/fmu/in/offboard_control_mode`, `/fmu/in/trajectory_setpoint`, `/fmu/in/vehicle_command`

## Prerequisites

### Install ROS 2 Humble (Ubuntu 22.04)
```bash
sudo apt update && sudo apt install -y software-properties-common
sudo add-apt-repository universe
sudo apt update && sudo apt install -y curl gnupg lsb-release

sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(source /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null

sudo apt update
sudo apt install -y ros-humble-desktop ros-dev-tools
```

### Install Dependencies
```bash
# ROS 2 packages
sudo apt install -y \
    ros-humble-cv-bridge \
    ros-humble-vision-msgs \
    ros-humble-image-transport \
    python3-opencv

# Python packages
pip3 install ultralytics numpy opencv-python
```

### Install px4_msgs
```bash
cd ~/ros2_followme_ws/src
git clone https://github.com/PX4/px4_msgs.git -b release/1.14
cd ~/ros2_followme_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select px4_msgs
```

## Build

```bash
cd ~/ros2_followme_ws
source /opt/ros/humble/setup.bash
colcon build
```

## Usage

### Terminal 1: PX4 SITL with Gazebo
```bash
cd /home/px4-wizard/ws/px4-ws/PX4-Autopilot
make px4_sitl gazebo-classic_iris_oak_d
```

### Terminal 2: Start MicroXRCE-DDS Agent
```bash
# Install if not already available
# sudo apt install ros-humble-micro-xrce-dds-agent

MicroXRCEAgent udp4 -p 8888
```

### Terminal 3: YOLO Detector
```bash
cd ~/ros2_followme_ws
source install/setup.bash
ros2 run yolo_detector detector_node
```

### Terminal 4: Follow-Me Controller
```bash
cd ~/ros2_followme_ws
source install/setup.bash
ros2 run followme_controller followme_node
```

### Terminal 5: Arm and Engage Offboard (Manual Method)
```bash
# In PX4 console (pxh>)
commander takeoff
commander mode offboard
```

## Testing

### Check Topics
```bash
source /opt/ros/humble/setup.bash
ros2 topic list
ros2 topic echo /yolo/target_position
ros2 topic hz /fmu/in/trajectory_setpoint
```

### Visualize Camera
```bash
# Install if needed: sudo apt install ros-humble-rqt-image-view
ros2 run rqt_image_view rqt_image_view /yolo/debug_image
```

### Monitor Detection
```bash
ros2 topic echo /yolo/detection_status
```

## Configuration

Edit parameters in `src/followme_controller/config/followme_params.yaml`:
- `follow_distance`: Distance behind target (meters)
- `follow_height`: Height above target (meters)
- `max_speed`: Maximum drone speed (m/s)
- `safety_radius`: Minimum distance from target (meters)
- `lost_timeout`: Time before entering LOST state (seconds)
- `enable_auto_arm`: Auto-arm when target detected (false for safety)

Load with:
```bash
ros2 run followme_controller followme_node --ros-args --params-file src/followme_controller/config/followme_params.yaml
```

## Safety Notes

⚠️ **IMPORTANT SAFETY CONSIDERATIONS**

1. **Auto-arm is DISABLED by default** - Manually arm and engage offboard mode for safety
2. **Test in simulation first** - Thoroughly test before hardware deployment
3. **Keep RC transmitter ready** - Can override at any time
4. **Monitor battery** - Auto-land on low battery
5. **Set geofence** - Configure in PX4 parameters
6. **Emergency stop** - Know how to kill motors if needed

## Troubleshooting

### No camera topics
- Check if Gazebo camera plugins loaded: `gz topic -l` (for Gazebo)
- Verify ROS 1 → ROS 2 bridge if using ROS 1 plugins
- Check GAZEBO_MODEL_PATH includes PX4 models

### px4_msgs not found
```bash
cd ~/ros2_followme_ws/src
git clone https://github.com/PX4/px4_msgs.git -b release/1.14
cd ~/ros2_followme_ws && colcon build --packages-select px4_msgs
```

### YOLO not detecting
- Check confidence threshold: Lower if needed
- Verify camera image quality: `ros2 topic echo /oak_d/rgb/image_raw --once`
- Check YOLO model installed: `yolo` command should work
- View debug image: `ros2 run rqt_image_view rqt_image_view /yolo/debug_image`

### Offboard mode rejected
- Ensure offboard control mode published before arming
- Check COM_OFF_LOSS_T parameter (default 1.0s)
- Verify trajectory setpoints are valid (no NaN values)
- Check PX4 console for error messages

## Development

### Add new parameters
1. Declare in node constructor: `self.declare_parameter('param_name', default_value)`
2. Add to config YAML file
3. Rebuild: `colcon build --packages-select <package_name>`

### Modify detection
Edit `yolo_detector/detector_node.py`:
- Change confidence threshold
- Filter for different classes
- Adjust 3D position estimation

### Modify controller
Edit `followme_controller/followme_node.py`:
- Change follow distance/height
- Adjust state machine logic
- Add obstacle avoidance
- Implement smarter tracking

## License

BSD-3-Clause (following PX4 Autopilot)

## Contact

For issues, refer to:
- [PX4 Documentation](https://docs.px4.io/)
- [ROS 2 Documentation](https://docs.ros.org/en/humble/)
- Project README: `/home/px4-wizard/ws/px4-ws/PX4-Autopilot/FOLLOWME_README.md`
