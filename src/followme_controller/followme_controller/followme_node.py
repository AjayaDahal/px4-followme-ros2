#!/usr/bin/env python3
"""
Follow-Me Offboard Controller for PX4 Drone

Subscribes to:
    /yolo/target_position (geometry_msgs/PointStamped) - 3D position of target
    /yolo/detection_status (std_msgs/Bool) - Detection status
    /fmu/out/vehicle_local_position (px4_msgs/VehicleLocalPosition) - Drone position
    /fmu/out/vehicle_status (px4_msgs/VehicleStatus) - Vehicle status

Publishes:
    /fmu/in/offboard_control_mode (px4_msgs/OffboardControlMode) - Control mode
    /fmu/in/trajectory_setpoint (px4_msgs/TrajectorySetpoint) - Position setpoints
    /fmu/in/vehicle_command (px4_msgs/VehicleCommand) - Commands (arm, offboard, etc.)
"""

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from geometry_msgs.msg import PointStamped
from std_msgs.msg import Bool
import numpy as np
import math

try:
    from px4_msgs.msg import OffboardControlMode, TrajectorySetpoint, VehicleCommand
    from px4_msgs.msg import VehicleLocalPosition, VehicleStatus
    PX4_MSGS_AVAILABLE = True
except ImportError:
    PX4_MSGS_AVAILABLE = False
    print("WARNING: px4_msgs not installed. Install with:")
    print("  cd ~/ros2_ws/src")
    print("  git clone https://github.com/PX4/px4_msgs.git")
    print("  cd ~/ros2_ws && colcon build --packages-select px4_msgs")


class FollowMeState:
    """State machine states"""
    IDLE = 0
    ARMING = 1
    TAKING_OFF = 2
    TRACKING = 3
    LOST = 4
    LANDING = 5


class FollowMeController(Node):
    """
    ROS 2 node for offboard follow-me control
    """

    def __init__(self):
        super().__init__('followme_controller')

        # Declare parameters
        self.declare_parameter('follow_distance', 3.0)  # meters behind target
        self.declare_parameter('follow_height', 2.0)  # meters above target
        self.declare_parameter('max_speed', 2.0)  # m/s
        self.declare_parameter('lost_timeout', 5.0)  # seconds
        self.declare_parameter('safety_radius', 1.5)  # minimum distance
        self.declare_parameter('takeoff_height', 2.5)  # meters
        self.declare_parameter('enable_auto_arm', False)  # safety: manual arm by default

        # Get parameters
        self.follow_distance = self.get_parameter('follow_distance').value
        self.follow_height = self.get_parameter('follow_height').value
        self.max_speed = self.get_parameter('max_speed').value
        self.lost_timeout = self.get_parameter('lost_timeout').value
        self.safety_radius = self.get_parameter('safety_radius').value
        self.takeoff_height = self.get_parameter('takeoff_height').value
        self.enable_auto_arm = self.get_parameter('enable_auto_arm').value

        # State
        self.state = FollowMeState.IDLE
        self.target_position = None  # [x, y, z] in camera frame
        self.target_last_seen = None
        self.drone_position = None  # [x, y, z] in NED frame
        self.drone_yaw = 0.0
        self.home_position = None
        self.offboard_counter = 0

        # QoS profile for PX4 topics (best effort, volatile)
        qos_profile = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )

        if not PX4_MSGS_AVAILABLE:
            self.get_logger().error('px4_msgs not available - controller will not function!')
            return

        # Subscribers
        self.target_sub = self.create_subscription(
            PointStamped,
            '/yolo/target_position',
            self.target_callback,
            10
        )

        self.detection_sub = self.create_subscription(
            Bool,
            '/yolo/detection_status',
            self.detection_callback,
            10
        )

        self.position_sub = self.create_subscription(
            VehicleLocalPosition,
            '/fmu/out/vehicle_local_position',
            self.position_callback,
            qos_profile
        )

        self.status_sub = self.create_subscription(
            VehicleStatus,
            '/fmu/out/vehicle_status',
            self.status_callback,
            qos_profile
        )

        # Publishers
        self.offboard_mode_pub = self.create_publisher(
            OffboardControlMode,
            '/fmu/in/offboard_control_mode',
            qos_profile
        )

        self.trajectory_pub = self.create_publisher(
            TrajectorySetpoint,
            '/fmu/in/trajectory_setpoint',
            qos_profile
        )

        self.command_pub = self.create_publisher(
            VehicleCommand,
            '/fmu/in/vehicle_command',
            qos_profile
        )

        # Control loop timer (50 Hz)
        self.timer = self.create_timer(0.02, self.control_loop)

        self.get_logger().info('Follow-Me Controller initialized')
        self.get_logger().info(f'Follow distance: {self.follow_distance}m')
        self.get_logger().info(f'Follow height: {self.follow_height}m')
        self.get_logger().info(f'Max speed: {self.max_speed}m/s')
        self.get_logger().info(f'Auto-arm: {self.enable_auto_arm}')
        if not self.enable_auto_arm:
            self.get_logger().info('Manual control: Use QGC or commander to arm and engage offboard')

    def target_callback(self, msg):
        """Update target position from YOLO detector"""
        # Target is in camera frame [x_forward, y_right, z_down]
        self.target_position = [msg.point.x, msg.point.y, msg.point.z]
        self.target_last_seen = self.get_clock().now()

    def detection_callback(self, msg):
        """Update detection status"""
        if msg.data:
            self.target_last_seen = self.get_clock().now()
        else:
            # Check for timeout
            if self.target_last_seen is not None:
                elapsed = (self.get_clock().now() - self.target_last_seen).nanoseconds / 1e9
                if elapsed > self.lost_timeout and self.state == FollowMeState.TRACKING:
                    self.get_logger().warn('Target lost! Entering LOST state')
                    self.state = FollowMeState.LOST

    def position_callback(self, msg):
        """Update drone position"""
        self.drone_position = [msg.x, msg.y, msg.z]
        self.drone_yaw = msg.heading

        # Store home position on first callback
        if self.home_position is None and msg.xy_valid and msg.z_valid:
            self.home_position = [msg.x, msg.y, msg.z]
            self.get_logger().info(f'Home position set: {self.home_position}')

    def status_callback(self, msg):
        """Monitor vehicle status"""
        # Could add logic here for mode changes, arming status, etc.
        pass

    def control_loop(self):
        """Main control loop"""
        if not PX4_MSGS_AVAILABLE:
            return

        # Always publish offboard control mode heartbeat
        self.publish_offboard_control_mode()

        # State machine
        if self.state == FollowMeState.IDLE:
            self.handle_idle()

        elif self.state == FollowMeState.ARMING:
            self.handle_arming()

        elif self.state == FollowMeState.TAKING_OFF:
            self.handle_takeoff()

        elif self.state == FollowMeState.TRACKING:
            self.handle_tracking()

        elif self.state == FollowMeState.LOST:
            self.handle_lost()

        elif self.state == FollowMeState.LANDING:
            self.handle_landing()

    def handle_idle(self):
        """IDLE state - wait for manual engagement or target detection"""
        if self.target_position is not None and self.enable_auto_arm:
            self.get_logger().info('Target detected - initiating auto-arm sequence')
            self.state = FollowMeState.ARMING
            self.offboard_counter = 0

    def handle_arming(self):
        """ARMING state - arm and engage offboard mode"""
        # Send some offboard setpoints before arming
        if self.offboard_counter < 10:
            self.publish_hover_setpoint()
            self.offboard_counter += 1
            return

        # Engage offboard mode
        if self.offboard_counter == 10:
            self.send_vehicle_command(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
            self.get_logger().info('Engaging offboard mode')

        # Arm
        if self.offboard_counter == 15:
            self.send_vehicle_command(VehicleCommand.VEHICLE_CMD_COMPONENT_ARM_DISARM, 1.0)
            self.get_logger().info('Arming')

        self.offboard_counter += 1

        # Transition to takeoff
        if self.offboard_counter > 20:
            self.state = FollowMeState.TAKING_OFF
            self.get_logger().info('Taking off')

    def handle_takeoff(self):
        """TAKING_OFF state - climb to operating height"""
        if self.drone_position is None or self.home_position is None:
            return

        # Takeoff setpoint: hover at takeoff height
        target_x = self.home_position[0]
        target_y = self.home_position[1]
        target_z = self.home_position[2] - self.takeoff_height  # NED: negative is up

        self.publish_position_setpoint(target_x, target_y, target_z, 0.0)

        # Check if reached takeoff height
        current_height = -(self.drone_position[2] - self.home_position[2])
        if current_height > self.takeoff_height - 0.3:
            self.state = FollowMeState.TRACKING
            self.get_logger().info('Takeoff complete - entering TRACKING mode')

    def handle_tracking(self):
        """TRACKING state - follow the detected target"""
        if self.target_position is None:
            # No target data yet, hold position
            self.publish_hover_setpoint()
            return

        # Check for timeout
        if self.target_last_seen is not None:
            elapsed = (self.get_clock().now() - self.target_last_seen).nanoseconds / 1e9
            if elapsed > self.lost_timeout:
                self.get_logger().warn('Target lost!')
                self.state = FollowMeState.LOST
                return

        # Compute follow position
        follow_pos = self.compute_follow_position()

        if follow_pos is not None:
            self.publish_position_setpoint(follow_pos[0], follow_pos[1], follow_pos[2], 0.0)
        else:
            self.publish_hover_setpoint()

    def handle_lost(self):
        """LOST state - hover in place, wait for target to reappear"""
        self.publish_hover_setpoint()

        # Check if target reappeared
        if self.target_last_seen is not None:
            elapsed = (self.get_clock().now() - self.target_last_seen).nanoseconds / 1e9
            if elapsed < 1.0:  # Target seen within last second
                self.get_logger().info('Target reacquired - resuming TRACKING')
                self.state = FollowMeState.TRACKING

    def handle_landing(self):
        """LANDING state - land the drone"""
        self.send_vehicle_command(VehicleCommand.VEHICLE_CMD_NAV_LAND)
        self.get_logger().info('Landing')
        self.state = FollowMeState.IDLE

    def compute_follow_position(self):
        """
        Compute desired follow position in NED frame
        Target is behind and above the detected person
        """
        if self.drone_position is None or self.target_position is None:
            return None

        # Target position in camera frame: [x_forward, y_right, z_down]
        target_cam = self.target_position

        # Transform to drone body frame (same as camera for forward-facing camera)
        target_body = target_cam

        # Transform to NED frame using drone yaw
        cos_yaw = math.cos(self.drone_yaw)
        sin_yaw = math.sin(self.drone_yaw)

        # Rotate around Z-axis (yaw)
        target_ned_x = cos_yaw * target_body[0] - sin_yaw * target_body[1]
        target_ned_y = sin_yaw * target_body[0] + cos_yaw * target_body[1]
        target_ned_z = target_body[2]

        # Target position in NED frame (absolute)
        target_abs_x = self.drone_position[0] + target_ned_x
        target_abs_y = self.drone_position[1] + target_ned_y
        target_abs_z = self.drone_position[2] + target_ned_z

        # Compute follow position: behind and above target
        # "Behind" means opposite to target's motion direction
        # For simplicity, maintain current offset
        follow_x = target_abs_x - self.follow_distance * cos_yaw
        follow_y = target_abs_y - self.follow_distance * sin_yaw
        follow_z = target_abs_z - self.follow_height  # NED: negative is up

        # Safety check: maintain minimum distance
        dist = math.sqrt((follow_x - target_abs_x)**2 + (follow_y - target_abs_y)**2)
        if dist < self.safety_radius:
            # Adjust to maintain safety radius
            angle = math.atan2(follow_y - target_abs_y, follow_x - target_abs_x)
            follow_x = target_abs_x + self.safety_radius * math.cos(angle)
            follow_y = target_abs_y + self.safety_radius * math.sin(angle)

        return [follow_x, follow_y, follow_z]

    def publish_offboard_control_mode(self):
        """Publish offboard control mode (position control)"""
        msg = OffboardControlMode()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.position = True
        msg.velocity = False
        msg.acceleration = False
        msg.attitude = False
        msg.body_rate = False
        self.offboard_mode_pub.publish(msg)

    def publish_position_setpoint(self, x, y, z, yaw):
        """Publish position setpoint"""
        msg = TrajectorySetpoint()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.position = [float(x), float(y), float(z)]
        msg.yaw = float(yaw)
        msg.velocity = [float('nan'), float('nan'), float('nan')]
        msg.acceleration = [float('nan'), float('nan'), float('nan')]
        msg.jerk = [float('nan'), float('nan'), float('nan')]
        msg.thrust = [float('nan'), float('nan'), float('nan')]
        self.trajectory_pub.publish(msg)

    def publish_hover_setpoint(self):
        """Publish setpoint to hover at current position"""
        if self.drone_position is not None:
            self.publish_position_setpoint(
                self.drone_position[0],
                self.drone_position[1],
                self.drone_position[2],
                self.drone_yaw
            )

    def send_vehicle_command(self, command, param1=0.0, param2=0.0):
        """Send a vehicle command"""
        msg = VehicleCommand()
        msg.timestamp = int(self.get_clock().now().nanoseconds / 1000)
        msg.command = command
        msg.param1 = param1
        msg.param2 = param2
        msg.target_system = 1
        msg.target_component = 1
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        self.command_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)

    if not PX4_MSGS_AVAILABLE:
        print("ERROR: px4_msgs not available!")
        print("Install with:")
        print("  cd ~/ros2_ws/src")
        print("  git clone https://github.com/PX4/px4_msgs.git")
        print("  cd ~/ros2_ws && colcon build --packages-select px4_msgs")
        return

    node = FollowMeController()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
