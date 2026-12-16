"""Sim stand-in for the car's joystick and IMU while testing measure.py:
holds RB for SECONDS, publishes the true yaw rate as /sensors/imu/raw.
    python3 fake_rb_imu.py SECONDS"""
import sys
import time

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Imu, Joy

hold = float(sys.argv[1])
rclpy.init()
n = Node('fake_rb_imu')
imu = n.create_publisher(Imu, '/sensors/imu/raw', 10)
joy = n.create_publisher(Joy, '/joy', 10)


def gt(m):
    msg = Imu()
    msg.angular_velocity.z = m.twist.twist.angular.z
    imu.publish(msg)


def tick():
    msg = Joy()
    msg.buttons = [0] * 11
    msg.buttons[5] = int(time.time() - t0 < hold)
    joy.publish(msg)


n.create_subscription(Odometry, '/sim/ground_truth/odom', gt, 10)
n.create_timer(0.05, tick)
t0 = time.time()
while time.time() - t0 < hold + 2.0:
    rclpy.spin_once(n, timeout_sec=0.01)
