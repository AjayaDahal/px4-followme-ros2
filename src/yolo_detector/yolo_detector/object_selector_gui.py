#!/usr/bin/env python3
"""
Object Selector GUI for Follow-Me System

This node displays the camera feed and allows the user to select
which detected object to track by clicking on it.
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from geometry_msgs.msg import Point
from std_msgs.msg import Int32, Bool
from cv_bridge import CvBridge
import cv2
import numpy as np
from threading import Lock


class ObjectSelectorGUI(Node):
    """GUI for selecting which detected object to track"""

    def __init__(self):
        super().__init__('object_selector_gui')

        # Parameters
        self.declare_parameter('window_name', 'Follow-Me Object Selector')
        self.declare_parameter('display_width', 1280)
        self.declare_parameter('display_height', 800)

        self.window_name = self.get_parameter('window_name').value
        self.display_width = self.get_parameter('display_width').value
        self.display_height = self.get_parameter('display_height').value

        # CV Bridge
        self.bridge = CvBridge()
        self.image_lock = Lock()
        self.current_image = None
        self.detections = []
        self.selected_id = -1

        # Subscriptions
        self.image_sub = self.create_subscription(
            Image,
            '/yolo/debug_image',
            self.image_callback,
            10
        )

        self.detection_status_sub = self.create_subscription(
            Bool,
            '/yolo/detection_status',
            self.detection_status_callback,
            10
        )

        # Publishers
        self.selected_id_pub = self.create_publisher(
            Int32,
            '/yolo/selected_object_id',
            10
        )

        # Create OpenCV window
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window_name, self.display_width, self.display_height)
        cv2.setMouseCallback(self.window_name, self.mouse_callback)

        # Timer for display updates
        self.display_timer = self.create_timer(0.033, self.update_display)  # 30 Hz

        self.get_logger().info('Object Selector GUI started')
        self.get_logger().info('Click on a detected person to select tracking target')
        self.get_logger().info('Press "q" to quit, "c" to clear selection, "a" to auto-select closest')

    def image_callback(self, msg):
        """Receive debug image with detections"""
        with self.image_lock:
            try:
                self.current_image = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
            except Exception as e:
                self.get_logger().error(f'Error converting image: {e}')

    def detection_status_callback(self, msg):
        """Track detection status"""
        pass  # Could use this for visual feedback

    def mouse_callback(self, event, x, y, flags, param):
        """Handle mouse clicks for object selection"""
        if event == cv2.EVENT_LBUTTONDOWN:
            # Scale click coordinates if image was resized
            if self.current_image is not None:
                h, w = self.current_image.shape[:2]
                actual_x = int(x * w / self.display_width)
                actual_y = int(y * h / self.display_height)

                self.get_logger().info(f'Clicked at ({actual_x}, {actual_y})')

                # For now, publish a trigger to select closest person
                # In a full implementation, you'd match click to bounding boxes
                msg = Int32()
                msg.data = 0  # Select primary target
                self.selected_id_pub.publish(msg)
                self.selected_id = 0

                self.get_logger().info('Selected primary target for tracking')

    def update_display(self):
        """Update the display window"""
        with self.image_lock:
            if self.current_image is None:
                # Show waiting screen
                waiting_img = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(waiting_img, 'Waiting for camera feed...',
                           (50, 240), cv2.FONT_HERSHEY_SIMPLEX,
                           1, (255, 255, 255), 2)
                cv2.putText(waiting_img, 'Make sure YOLO detector is running',
                           (50, 280), cv2.FONT_HERSHEY_SIMPLEX,
                           0.7, (200, 200, 200), 1)
                display_img = waiting_img
            else:
                display_img = self.current_image.copy()

                # Add instructions overlay
                overlay = display_img.copy()
                h, w = overlay.shape[:2]

                # Semi-transparent background for text
                cv2.rectangle(overlay, (10, 10), (w-10, 120), (0, 0, 0), -1)
                display_img = cv2.addWeighted(display_img, 0.7, overlay, 0.3, 0)

                # Instructions
                cv2.putText(display_img, 'Follow-Me Object Selector',
                           (20, 35), cv2.FONT_HERSHEY_SIMPLEX,
                           0.8, (0, 255, 0), 2)
                cv2.putText(display_img, 'Click on person to track | Q: Quit | C: Clear | A: Auto-select',
                           (20, 65), cv2.FONT_HERSHEY_SIMPLEX,
                           0.6, (255, 255, 255), 1)

                # Show selection status
                if self.selected_id >= 0:
                    status = f'Tracking: Target {self.selected_id} (GREEN box)'
                    cv2.putText(display_img, status,
                               (20, 95), cv2.FONT_HERSHEY_SIMPLEX,
                               0.6, (0, 255, 0), 2)
                else:
                    cv2.putText(display_img, 'No target selected',
                               (20, 95), cv2.FONT_HERSHEY_SIMPLEX,
                               0.6, (0, 0, 255), 2)

        # Display the image
        cv2.imshow(self.window_name, display_img)

        # Handle keyboard input
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            self.get_logger().info('Quit requested')
            rclpy.shutdown()
        elif key == ord('c'):
            self.selected_id = -1
            msg = Int32()
            msg.data = -1  # Clear selection
            self.selected_id_pub.publish(msg)
            self.get_logger().info('Selection cleared')
        elif key == ord('a'):
            msg = Int32()
            msg.data = 0  # Auto-select
            self.selected_id_pub.publish(msg)
            self.selected_id = 0
            self.get_logger().info('Auto-select enabled (closest person)')

    def destroy_node(self):
        """Cleanup"""
        cv2.destroyAllWindows()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)

    try:
        node = ObjectSelectorGUI()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
