# Follow-Me System - Quick Reference

## 🚀 Quick Start (Testing)

### Option 1: Automated Launch
```bash
cd ~/ros2_followme_ws
./launch_test.sh
```

### Option 2: Manual Launch

**Terminal 1: PX4 SITL**
```bash
cd /home/px4-wizard/ws/px4-ws/PX4-Autopilot
make px4_sitl gazebo-classic_iris_oak_d
```

**Terminal 2: PX4 Bridge**
```bash
MicroXRCEAgent udp4 -p 8888
```

**Terminal 3: YOLO Detector**
```bash
cd ~/ros2_followme_ws && source install/setup.bash
ros2 run yolo_detector detector_node
```

**Terminal 4: Object Selector GUI** (Optional)
```bash
cd ~/ros2_followme_ws && source install/setup.bash
ros2 run yolo_detector object_selector_gui
```

**Terminal 5: Follow Controller**
```bash
cd ~/ros2_followme_ws && source install/setup.bash
ros2 run followme_controller followme_node
```

**Terminal 6: Engage Offboard Mode** (in PX4 console)
```bash
pxh> commander takeoff
pxh> commander mode offboard
```

## 🎯 Object Selection

### GUI (Recommended)
- **Click** on person → Select target
- **Press 'a'** → Auto-select closest
- **Press 'c'** → Clear selection
- **Press 'q'** → Quit

### Command Line
```bash
# Select primary target
ros2 topic pub --once /yolo/selected_object_id std_msgs/Int32 "data: 0"

# Clear selection
ros2 topic pub --once /yolo/selected_object_id std_msgs/Int32 "data: -1"
```

### Auto Mode (Default)
By default, tracks the closest detected person automatically.

## 📊 Monitoring

```bash
# Detection status
ros2 topic echo /yolo/detection_status

# Target position
ros2 topic echo /yolo/target_position

# Control commands
ros2 topic echo /fmu/in/trajectory_setpoint

# Check rates
ros2 topic hz /yolo/target_position
ros2 topic hz /fmu/in/offboard_control_mode

# View camera
ros2 run rqt_image_view rqt_image_view /yolo/debug_image
```

## 🎮 QGroundControl Integration

### Video Streaming
```bash
# Install GStreamer (once)
sudo apt install gstreamer1.0-tools gstreamer1.0-plugins-*

# Stream to QGC (UDP port 5600)
gst-launch-1.0 -v v4l2src ! \
  video/x-raw,width=1280,height=800,framerate=30/1 ! \
  videoconvert ! \
  x264enc tune=zerolatency bitrate=2000 ! \
  rtph264pay ! \
  udpsink host=127.0.0.1 port=5600
```

In QGC: **Settings > General > Video > Enable streaming**

### Note
QGC doesn't support object selection UI (yet). Use our GUI tool instead.

## 🧪 Test Scenarios

### Test World with 3 People
Use the pre-configured test world:
```bash
cd /home/px4-wizard/ws/px4-ws/PX4-Autopilot

# Edit iris_oak_d airframe to use test world
# Or spawn people manually in Gazebo
```

People in test world:
- **Person 1**: Standing at (5, 0, 0)
- **Person 2**: Walking in circle
- **Person 3**: Walking straight path

## ⚙️ Configuration

Edit: `~/ros2_followme_ws/src/followme_controller/config/followme_params.yaml`

```yaml
follow_distance: 3.0      # meters
follow_height: 2.0        # meters above target
max_speed: 2.0           # m/s
safety_radius: 1.5        # minimum distance
lost_timeout: 5.0         # seconds
takeoff_height: 2.5       # meters
enable_auto_arm: false    # manual arm for safety
```

Reload with:
```bash
ros2 run followme_controller followme_node --ros-args \
  --params-file src/followme_controller/config/followme_params.yaml
```

## 🐛 Troubleshooting

### No camera feed
```bash
ros2 topic list | grep camera
ros2 topic hz /oak_d/rgb/image_raw
```

### No detections
- Check YOLO loaded (look for "YOLOv8n" in logs)
- Verify person in camera view (70° FOV, forward-facing)
- Lower confidence: Edit detector_node.py, set to 0.3

### Drone not following
```bash
# Check controller state (should see "TRACKING")
ros2 topic echo /fmu/in/trajectory_setpoint

# Check detection publishing
ros2 topic hz /yolo/target_position

# Verify offboard mode
# In PX4 console: commander status
```

### GUI won't open
```bash
# Check display
echo $DISPLAY

# Install OpenCV
pip3 install opencv-python

# Check image publishing
ros2 topic hz /yolo/debug_image
```

## 📁 Important Files

- **Testing Guide**: `~/ros2_followme_ws/TESTING_GUIDE.md`
- **Workspace README**: `~/ros2_followme_ws/README.md`
- **Config File**: `~/ros2_followme_ws/src/followme_controller/config/followme_params.yaml`
- **Test World**: `~/ws/px4-ws/PX4-Autopilot/Tools/simulation/gazebo-classic/sitl_gazebo-classic/worlds/iris_oak_d_test.world`
- **Launch Script**: `~/ros2_followme_ws/launch_test.sh`

## 🔧 Rebuild After Changes

```bash
cd ~/ros2_followme_ws
source /opt/ros/humble/setup.bash
colcon build
source install/setup.bash
```

Or rebuild single package:
```bash
colcon build --packages-select yolo_detector
colcon build --packages-select followme_controller
```

## ⚠️ Safety

- Always test in simulation first
- Keep RC transmitter ready for manual override
- Start with `enable_auto_arm: false`
- Test in open area away from people
- Maintain visual line of sight
- Monitor battery levels

## 📞 Debugging Help

```bash
# Node info
ros2 node list
ros2 node info /yolo_detector

# Parameter list
ros2 param list /followme_controller

# Service list
ros2 service list

# Topic info
ros2 topic info /yolo/target_position

# Enable debug logging
ros2 run yolo_detector detector_node --ros-args --log-level debug
```

---

**Status**: System ready for testing! 🎉
**Next**: Run `./launch_test.sh` or see TESTING_GUIDE.md
