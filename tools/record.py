"""Record the sim car for the website at 25 Hz: pose and speed from the simulator's ground truth,
s and d as the controller sees them, the drive command, and a trial counter (+1 per reset on /initialpose).
    python3 record.py OUT.csv SECONDS     (rows are flushed as they come, so it can be killed)"""
import csv
import math
import sys
import time

import rclpy
from rclpy.node import Node
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry

out, duration = sys.argv[1], float(sys.argv[2])
rclpy.init()
node = Node('site_recorder')
st = {'gt': None, 's': float('nan'), 'd': float('nan'), 'cmd_v': 0.0, 'steer': 0.0, 'trial': 0, 'reset_t': 0.0}
node.create_subscription(Odometry, '/sim/ground_truth/odom', lambda m: st.update(gt=m), 10)
node.create_subscription(Odometry, '/car_state/frenet/odom',
                         lambda m: st.update(s=m.pose.pose.position.x, d=m.pose.pose.position.y), 10)
node.create_subscription(AckermannDriveStamped, '/drive',
                         lambda m: st.update(cmd_v=m.drive.speed, steer=m.drive.steering_angle), 10)


def reset(_):
    if time.time() - st['reset_t'] > 1.0:      # a reset is sent 3 times: count it once
        st['trial'] += 1
    st['reset_t'] = time.time()


node.create_subscription(PoseWithCovarianceStamped, '/initialpose', reset, 10)
f = open(out, 'w', newline='')
w = csv.writer(f)
w.writerow(['t', 'x', 'y', 'yaw', 'v', 's', 'd', 'cmd_v', 'steer', 'trial'])
t0 = time.time()


def sample():
    m = st['gt']
    if m is None:
        return
    q = m.pose.pose.orientation
    yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y ** 2 + q.z ** 2))
    w.writerow([f'{time.time() - t0:.3f}', f'{m.pose.pose.position.x:.4f}', f'{m.pose.pose.position.y:.4f}',
                f'{yaw:.4f}', f'{m.twist.twist.linear.x:.3f}', f"{st['s']:.3f}", f"{st['d']:.4f}",
                f"{st['cmd_v']:.3f}", f"{st['steer']:.4f}", st['trial']])
    f.flush()


node.create_timer(0.04, sample)
while time.time() - t0 < duration:
    rclpy.spin_once(node, timeout_sec=0.01)
f.close()
