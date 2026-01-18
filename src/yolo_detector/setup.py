from setuptools import setup
import os
from glob import glob

package_name = 'yolo_detector'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'resource'), glob('resource/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='PX4 Development Team',
    maintainer_email='dev@px4.io',
    description='YOLO-based person detection for follow-me drone system',
    license='BSD-3-Clause',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'detector_node = yolo_detector.detector_node:main',
            'object_selector_gui = yolo_detector.object_selector_gui:main',
        ],
    },
)
