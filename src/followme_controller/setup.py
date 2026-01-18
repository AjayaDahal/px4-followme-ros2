from setuptools import setup
import os
from glob import glob

package_name = 'followme_controller'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='PX4 Development Team',
    maintainer_email='dev@px4.io',
    description='Offboard controller for follow-me drone behavior',
    license='BSD-3-Clause',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'followme_node = followme_controller.followme_node:main',
        ],
    },
)
