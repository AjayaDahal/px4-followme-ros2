# Follow-Me System Testing Guide

This guide explains how to test and operate the follow-me system with object selection capabilities.

## Quick Start Testing

### 1. Launch Simulation with Test World

The test world includes 3 animated people:
- **Person 1**: Standing still at position (5, 0, 0)
- **Person 2**: Walking in a circle
- **Person 3**: Walking back and forth

**Method 1: Using Environment Variable (Recommended)**
```bash
cd /home/px4-wizard/ws/px4-ws/PX4-Autopilot
export PX4_SITL_WORLD=iris_oak_d_test
make px4_sitl gazebo-classic_iris_oak_d
```

**Method 2: One-liner**
```bash
cd /home/px4-wizard/ws/px4-ws/PX4-Autopilot
PX4_SITL_WORLD=iris_oak_d_test make px4_sitl gazebo-classic_iris_oak_d
```

**Note**: If Gazebo opens but shows empty world, the actors might not render initially. Wait a few seconds or add people manually in Gazebo (Insert tab > Models).

### 2. Start ROS 2 Bridge (if using ROS 1 Gazebo plugins)

```bash
# Terminal 2: Start ros1_bridge
source /opt/ros/humble/setup.bash
ros2 run ros1_bridge dynamic_bridge --bridge-all-topics
```

OR use MicroXRCE-DDS agent:
```bash
# Terminal 2: PX4 <-> ROS 2 Bridge
MicroXRCEAgent udp4 -p 8888
```

### 3. Launch YOLO Detector

```bash
# Terminal 3: YOLO Detector
cd ~/ros2_followme_ws
source install/setup.bash
ros2 run yolo_detector detector_node
```

### 4. Launch Object Selector GUI (Optional)

```bash
# Terminal 4: Object Selection GUI
cd ~/ros2_followme_ws
source install/setup.bash
ros2 run yolo_detector object_selector_gui
```

This will show the camera feed with detection overlays. Click on a person to select them as the tracking target.

### 5. Launch Follow-Me Controller

```bash
# Terminal 5: Follow-Me Controller
cd ~/ros2_followme_ws
source install/setup.bash
ros2 run followme_controller followme_node --ros-args --params-file src/followme_controller/config/followme_params.yaml
```

### 6. Arm and Engage

In the PX4 console (Terminal 1):
```bash
pxh> commander takeoff
pxh> commander mode offboard
```

The drone should now follow the selected person!

## Object Selection Methods

### Method 1: Auto-Select (Default)
By default, the YOLO detector tracks the **closest person**. No manual selection needed.

### Method 2: GUI Selection
Use the object selector GUI to:
- **Click** on a person in the camera view to track them
- **Press 'a'** to auto-select the closest person
- **Press 'c'** to clear selection (stops tracking)
- **Press 'q'** to quit the GUI

### Method 3: ROS 2 Command Line
Manually publish selection:
```bash
# Select target ID 0 (first/closest person)
ros2 topic pub --once /yolo/selected_object_id std_msgs/Int32 "data: 0"

# Clear selection
ros2 topic pub --once /yolo/selected_object_id std_msgs/Int32 "data: -1"
```

### Method 4: From Code
Modify `detector_node.py` to change selection logic:
- Track largest bounding box
- Track person in center of frame
- Track by color/appearance features

## QGroundControl Integration

### Video Streaming to QGC

#### Option 1: GStreamer Pipeline (Recommended)

Install GStreamer:
```bash
sudo apt-get install gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly
```

Stream camera to QGC:
```bash
# Terminal: Stream video
ros2 run image_transport republish compressed raw --ros-args \
  -r in/compressed:=/oak_d/rgb/image_raw/compressed \
  -r out:=/camera/stream | \
gst-launch-1.0 -v fdsrc ! \
  videoconvert ! \
  x264enc tune=zerolatency bitrate=1000 speed-preset=superfast ! \
  rtph264pay ! \
  udpsink host=127.0.0.1 port=5600
```

In QGroundControl:
1. Go to **Application Settings > General**
2. Enable **Video Streaming**
3. Set source to: `rtsp://127.0.0.1:5600`

#### Option 2: MAVLINK Camera Protocol

Modify `iris_oak_d.sdf` to add MAVLink camera plugin (more complex, future enhancement).

### Object Selection in QGC

**Current Limitation**: QGroundControl doesn't have built-in object annotation/selection UI.

**Workarounds**:
1. **Use our GUI tool** (simplest) - runs alongside QGC
2. **Custom QGC Plugin** - develop a QGC plugin with clickable video overlay
3. **Web Interface** - create web dashboard with video + selection
4. **Mission Planning** - pre-define target zones in QGC missions

### Alternative: ROS 2 RQt Tools

View camera feed with RQt:
```bash
# View debug image with detections
ros2 run rqt_image_view rqt_image_view /yolo/debug_image

# View raw camera
ros2 run rqt_image_view rqt_image_view /oak_d/rgb/image_raw
```

## Testing Scenarios

### Scenario 1: Track Standing Person
1. Launch simulation with test world
2. Start detector and controller
3. Drone should follow "person_standing" at (5, 0, 0)
4. Try moving in Gazebo by clicking-dragging the person model

### Scenario 2: Track Moving Person
1. Select "person_walking_circle" using GUI
2. Drone should follow the person walking in a circle
3. Observe smooth trajectory tracking

### Scenario 3: Target Loss Recovery
1. Track any person
2. Delete the person model in Gazebo (right-click > Delete)
3. Drone should hover in place (LOST state)
4. Respawn person within 5 seconds
5. Drone should resume tracking

### Scenario 4: Multi-Person Selection
1. Launch with all 3 people visible
2. Use GUI to click on different people
3. Observe drone switching targets

### Scenario 5: Safety Radius
1. Set follow_distance to 1.0m in config
2. Set safety_radius to 2.0m
3. Drone should maintain minimum 2m distance

## Monitoring and Debugging

### View Topics
```bash
# List all topics
ros2 topic list

# Monitor detection
ros2 topic echo /yolo/target_position
ros2 topic echo /yolo/detection_status

# Monitor control
ros2 topic echo /fmu/in/trajectory_setpoint
ros2 topic hz /fmu/in/offboard_control_mode
```

### Check Node Status
```bash
ros2 node info /yolo_detector
ros2 node info /followme_controller
ros2 node info /object_selector_gui
```

### View Logs
```bash
# Real-time logs
ros2 run rqt_console rqt_console

# Or terminal output with colors
ros2 run yolo_detector detector_node --ros-args --log-level debug
```

### RViz Visualization
```bash
# Launch RViz to see drone position, target position, etc.
rviz2
# Add TF, Camera, PointCloud displays
```

## Adding Custom Test Scenarios

### Add More People to World

Edit `iris_oak_d_test.world` and add more `<actor>` elements. Example:

```xml
<actor name="person_running">
  <pose>15 0 0 0 0 0</pose>
  <skin>
    <filename>walk.dae</filename>
  </skin>
  <animation name="walking">
    <filename>walk.dae</filename>
    <interpolate_x>true</interpolate_x>
  </animation>
  <script>
    <loop>true</loop>
    <auto_start>true</auto_start>
    <trajectory id="0" type="walking">
      <waypoint>
        <time>0</time>
        <pose>15 0 0 0 0 0</pose>
      </waypoint>
      <waypoint>
        <time>5</time>
        <pose>15 20 0 0 0 1.57</pose>
      </waypoint>
      <!-- Add more waypoints -->
    </trajectory>
  </script>
</actor>
```

### Add Obstacles

Add models from Gazebo model database:
```xml
<include>
  <uri>model://jersey_barrier</uri>
  <pose>5 5 0 0 0 0</pose>
</include>
```

## Camera Feed to QGC - Complete Setup

### Using MAVROS for Video (Alternative)

If you're using MAVROS instead of native ROS 2:

```bash
# Install MAVROS
sudo apt install ros-humble-mavros ros-humble-mavros-extras

# Stream camera via MAVROS
ros2 run image_transport republish raw compressed --ros-args \
  -r in:=/yolo/debug_image \
  -r out/compressed:=/camera/image/compressed

# Configure QGC to receive on UDP port
```

## Performance Tuning

### Optimize YOLO Performance
- Use GPU: Set CUDA environment variables
- Lower resolution: Resize images before inference
- Use lighter model: YOLOv8n → YOLOv5n-lite

```python
# In detector_node.py, add image resizing:
image_resized = cv2.resize(cv_image, (640, 384))  # Lower resolution
results = self.model(image_resized)
```

### Optimize Control Loop
- Tune PID gains (future enhancement)
- Adjust follow_distance and max_speed
- Increase control frequency if needed

## Troubleshooting

### No Camera Feed
```bash
# Check if topics are published
ros2 topic list | grep oak_d

# Check Gazebo plugins loaded
gz model --info iris_oak_d

# Try republishing
ros2 run image_transport republish raw raw --ros-args \
  -r in:=/camera/rgb/image_raw -r out:=/oak_d/rgb/image_raw
```

### No Person Detected
- Check YOLO is loaded: Look for model download messages
- Check camera is working: View with rqt_image_view
- Verify person is in camera FOV (70° forward-facing)
- Check confidence threshold (default 0.5)

### Drone Not Following
- Check offboard mode engaged: `commander mode offboard`
- Check detection publishing: `ros2 topic hz /yolo/target_position`
- Check controller state: Look for "TRACKING" in logs
- Verify trajectory publishing: `ros2 topic hz /fmu/in/trajectory_setpoint`

### GUI Not Showing
- Check X11 forwarding if SSH: `echo $DISPLAY`
- Install dependencies: `pip3 install opencv-python`
- Check image topic: `ros2 topic echo /yolo/debug_image --once`

## Next Steps

1. **Hardware Testing**: Deploy to real drone with OAK-D camera
2. **Advanced Selection**: Implement bounding box click detection
3. **QGC Plugin**: Develop custom QGC plugin for object selection
4. **Multi-Target**: Track multiple objects simultaneously
5. **Obstacle Avoidance**: Use depth map for collision avoidance
6. **Gesture Control**: Use poses/gestures for drone commands

## Safety Reminders

⚠️ **Always test in simulation first!**
⚠️ **Have RC override ready when testing on hardware**
⚠️ **Check battery before each flight**
⚠️ **Maintain visual line of sight**
⚠️ **Test in open area away from people initially**

---

For more information:
- Main README: `~/ros2_followme_ws/README.md`
- Project Overview: `~/ws/px4-ws/PX4-Autopilot/FOLLOWME_README.md`
