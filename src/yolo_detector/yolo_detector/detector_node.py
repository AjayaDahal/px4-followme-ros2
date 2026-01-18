#!/usr/bin/env python3
"""
YOLO-based Person Detection Node for Follow-Me Drone System

Subscribes to:
    /oak_d/rgb/image_raw (sensor_msgs/Image) - RGB camera feed
    /oak_d/depth/image_raw (sensor_msgs/Image) - Depth map

Publishes:
    /yolo/target_position (geometry_msgs/PointStamped) - 3D position of detected person
    /yolo/debug_image (sensor_msgs/Image) - Annotated image with detections
    /yolo/detection_status (std_msgs/Bool) - True if person detected
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from geometry_msgs.msg import PointStamped
from std_msgs.msg import Bool, Header
from cv_bridge import CvBridge
import cv2
import numpy as np

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("WARNING: ultralytics not installed. Install with: pip3 install ultralytics")


class YoloDetectorNode(Node):
    """
    ROS 2 node for YOLO-based person detection and 3D localization
    """

    def __init__(self):
        super().__init__('yolo_detector')

        # Declare parameters
        self.declare_parameter('confidence_threshold', 0.5)
        self.declare_parameter('target_class', 'person')
        self.declare_parameter('model_path', 'yolov8n.pt')  # nano model for speed
        self.declare_parameter('image_width', 1280)
        self.declare_parameter('image_height', 800)
        self.declare_parameter('camera_fov_h', 1.22173)  # 70 degrees in radians
        self.declare_parameter('publish_debug_image', True)

        # Get parameters
        self.confidence_threshold = self.get_parameter('confidence_threshold').value
        self.target_class = self.get_parameter('target_class').value
        self.model_path = self.get_parameter('model_path').value
        self.img_width = self.get_parameter('image_width').value
        self.img_height = self.get_parameter('image_height').value
        self.camera_fov_h = self.get_parameter('camera_fov_h').value
        self.publish_debug = self.get_parameter('publish_debug_image').value

        # Initialize YOLO model
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(self.model_path)
                self.get_logger().info(f'YOLO model loaded: {self.model_path}')
            except Exception as e:
                self.get_logger().error(f'Failed to load YOLO model: {e}')
                self.get_logger().info('Running in simulation mode (no actual detection)')
                self.model = None
        else:
            self.model = None
            self.get_logger().warn('YOLO not available - running in simulation mode')

        # CV Bridge for image conversion
        self.bridge = CvBridge()

        # Image buffers
        self.latest_rgb = None
        self.latest_depth = None
        self.rgb_timestamp = None

        # Camera intrinsics (calculated from FOV)
        self.fx = self.img_width / (2 * np.tan(self.camera_fov_h / 2))
        self.fy = self.fx  # Assuming square pixels
        self.cx = self.img_width / 2
        self.cy = self.img_height / 2

        # Subscribers
        self.rgb_sub = self.create_subscription(
            Image,
            '/oak_d/rgb/image_raw',
            self.rgb_callback,
            10
        )

        self.depth_sub = self.create_subscription(
            Image,
            '/oak_d/depth/image_raw',
            self.depth_callback,
            10
        )

        # Publishers
        self.target_pub = self.create_publisher(
            PointStamped,
            '/yolo/target_position',
            10
        )

        self.debug_pub = self.create_publisher(
            Image,
            '/yolo/debug_image',
            10
        )

        self.status_pub = self.create_publisher(
            Bool,
            '/yolo/detection_status',
            10
        )

        # Processing timer (30 Hz to match camera rate)
        self.timer = self.create_timer(0.033, self.process_callback)

        self.get_logger().info('YOLO Detector Node initialized')
        self.get_logger().info(f'Confidence threshold: {self.confidence_threshold}')
        self.get_logger().info(f'Target class: {self.target_class}')
        self.get_logger().info(f'Camera intrinsics: fx={self.fx:.2f}, fy={self.fy:.2f}')

    def rgb_callback(self, msg):
        """Store latest RGB image"""
        try:
            self.latest_rgb = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            self.rgb_timestamp = msg.header.stamp
        except Exception as e:
            self.get_logger().error(f'RGB conversion error: {e}')

    def depth_callback(self, msg):
        """Store latest depth image"""
        try:
            # Depth image is typically 32FC1 or 16UC1
            self.latest_depth = self.bridge.imgmsg_to_cv2(msg, desired_encoding='passthrough')
        except Exception as e:
            self.get_logger().error(f'Depth conversion error: {e}')

    def process_callback(self):
        """Main processing loop - run YOLO and publish results"""
        # Check if we have camera images
        if self.latest_rgb is None:
            if self.model is None:
                # Pure simulation mode - no camera, no YOLO
                # Create black image with simulated detection
                rgb_image = np.zeros((self.img_height, self.img_width, 3), dtype=np.uint8)
                self.rgb_timestamp = self.get_clock().now().to_msg()
            else:
                # Real YOLO mode but camera not ready yet
                return
        else:
            # We have camera images - use them
            rgb_image = self.latest_rgb.copy()

        detection_found = False

        # Run YOLO detection
        if self.model is not None:
            try:
                results = self.model(rgb_image, verbose=False)
                detection_found = self.process_detections(results[0], rgb_image)
            except Exception as e:
                self.get_logger().error(f'YOLO inference error: {e}')
        else:
            # Simulation mode - create fake detection for testing
            self.simulate_detection(rgb_image)
            detection_found = True

        # Publish detection status
        status_msg = Bool()
        status_msg.data = detection_found
        self.status_pub.publish(status_msg)

        # Publish debug image
        if self.publish_debug:
            try:
                debug_msg = self.bridge.cv2_to_imgmsg(rgb_image, encoding='bgr8')
                debug_msg.header.stamp = self.rgb_timestamp if self.rgb_timestamp else self.get_clock().now().to_msg()
                debug_msg.header.frame_id = 'oak_d_rgb_optical_frame'
                self.debug_pub.publish(debug_msg)
            except Exception as e:
                self.get_logger().error(f'Debug image publish error: {e}')

    def process_detections(self, results, image):
        """Process YOLO detections and publish target position"""
        detection_found = False

        # Filter for person detections
        boxes = results.boxes
        if boxes is None or len(boxes) == 0:
            return False

        # Get person detections (class 0 in COCO dataset)
        person_mask = boxes.cls == 0
        person_boxes = boxes[person_mask]

        if len(person_boxes) == 0:
            return False

        # Filter by confidence
        conf_mask = person_boxes.conf >= self.confidence_threshold
        person_boxes = person_boxes[conf_mask]

        if len(person_boxes) == 0:
            return False

        # Select largest detection (by area)
        areas = (person_boxes.xywh[:, 2] * person_boxes.xywh[:, 3]).cpu().numpy()
        target_idx = np.argmax(areas)
        target_box = person_boxes[target_idx]

        # Extract box coordinates (xyxy format)
        x1, y1, x2, y2 = target_box.xyxy[0].cpu().numpy()
        conf = target_box.conf[0].cpu().numpy()

        # Calculate center point
        cx_pixel = int((x1 + x2) / 2)
        cy_pixel = int((y1 + y2) / 2)

        # Get depth at center point
        target_3d = self.estimate_3d_position(cx_pixel, cy_pixel)

        if target_3d is not None:
            # Publish target position
            point_msg = PointStamped()
            point_msg.header.stamp = self.rgb_timestamp if self.rgb_timestamp else self.get_clock().now().to_msg()
            point_msg.header.frame_id = 'oak_d_camera_link'
            point_msg.point.x = target_3d[0]
            point_msg.point.y = target_3d[1]
            point_msg.point.z = target_3d[2]
            self.target_pub.publish(point_msg)
            detection_found = True

            # Draw on image
            cv2.rectangle(image, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
            label = f'Person {conf:.2f} | {target_3d[2]:.2f}m'
            cv2.putText(image, label, (int(x1), int(y1)-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            cv2.circle(image, (cx_pixel, cy_pixel), 5, (0, 0, 255), -1)

        return detection_found

    def estimate_3d_position(self, u, v):
        """
        Estimate 3D position from pixel coordinates and depth

        Args:
            u, v: Pixel coordinates

        Returns:
            [x, y, z] in camera frame (meters), or None if invalid
        """
        if self.latest_depth is None:
            return None

        # Ensure coordinates are within image bounds
        if u < 0 or u >= self.img_width or v < 0 or v >= self.img_height:
            return None

        # Get depth value (average small region for robustness)
        region_size = 5
        u1 = max(0, u - region_size)
        u2 = min(self.img_width, u + region_size)
        v1 = max(0, v - region_size)
        v2 = min(self.img_height, v + region_size)

        depth_region = self.latest_depth[v1:v2, u1:u2]
        depth = np.median(depth_region[depth_region > 0])

        if np.isnan(depth) or depth <= 0.2 or depth > 15.0:
            return None

        # Project to 3D using pinhole camera model
        # Camera frame: X forward, Y left, Z up
        z = depth
        x = (u - self.cx) * z / self.fx
        y = (v - self.cy) * z / self.fy

        # Convert to drone frame: X forward, Y right, Z down
        # Rotate coordinates
        x_drone = z
        y_drone = -x
        z_drone = -y

        return [x_drone, y_drone, z_drone]

    def simulate_detection(self, image):
        """
        Simulate detection for testing without YOLO
        Creates a fake detection at image center
        """
        h, w = image.shape[:2]
        cx, cy = w // 2, h // 2

        # Draw fake bounding box
        box_w, box_h = 200, 400
        x1 = cx - box_w // 2
        y1 = cy - box_h // 2
        x2 = cx + box_w // 2
        y2 = cy + box_h // 2

        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 255), 2)
        cv2.putText(image, 'SIMULATED PERSON', (x1, y1-10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.circle(image, (cx, cy), 5, (0, 0, 255), -1)

        # Publish fake target at 3 meters forward
        point_msg = PointStamped()
        point_msg.header.stamp = self.get_clock().now().to_msg()
        point_msg.header.frame_id = 'oak_d_camera_link'
        point_msg.point.x = 3.0  # 3 meters forward
        point_msg.point.y = 0.0
        point_msg.point.z = 0.0
        self.target_pub.publish(point_msg)


def main(args=None):
    rclpy.init(args=args)
    node = YoloDetectorNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
