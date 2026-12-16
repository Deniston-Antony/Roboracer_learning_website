#!/usr/bin/env bash
# Records every sim run the website shows. Runs INSIDE the larace_lab container on a private
# ROS_DOMAIN_ID (default 77, never 5 or 6), writes to $OUT (default /tmp/rc_site/out):
#   autotune.csv + autotune_path.csv   8 autotuner trials and the car's path during them
#   pp_safe.csv, pp_fast.csv           from standstill: real-car settings, and the best autotuner trial
#   measure.csv + measure_path.csv     steering sweep with measure.py (fake RB + IMU from ground truth)
#   raceline.csv                       the raceline the sim loaded
# Usage: record_sim.sh [tuning|laps|sweep]   (no argument: all three, in that order)
set -m      # job control: background jobs keep SIGINT, so the launch and its nodes can be stopped

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${OUT:-/tmp/rc_site/out}"; mkdir -p "$OUT"
source /opt/ros/humble/setup.bash && source ~/ws/install/setup.bash
export ROS_DOMAIN_ID="${SIM_DOMAIN:-77}"; unset DISPLAY      # no RViz window
export LAB_ROOT="${LAB_ROOT:-$HOME/ws/src/racinglab_26}"    # the stack sim launch needs it
log() { echo "[$(date +%T)] $*" | tee -a "$OUT/run.log"; }
pose() {  # x y yaw -> /initialpose. Wait until every known subscriber (gym_bridge, carstate, recorder)
          # is matched, or a quick publisher can send before the sim has found it and the reset is lost.
  local n; n=$(ros2 topic info /initialpose 2>/dev/null | sed -n 's/^Subscription count: //p')
  ros2 topic pub -w "${n:-1}" -r 10 -t 3 --keep-alive 1 /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
    "{header: {frame_id: map}, pose: {pose: {position: {x: $1, y: $2}, orientation: {z: $(python3 -c "import math;print(math.sin($3/2))"), w: $(python3 -c "import math;print(math.cos($3/2))")}}}}" > /dev/null
}
sim() { ros2 launch real_car team_launch.xml sim:=true map_name:=avz2 "$@" > "$OUT/sim_$1.log" 2>&1 & SIM=$!; sleep 15; }
stop_sim() { kill -INT $SIM; wait $SIM 2>/dev/null; sleep 2; }
set_pp() { for kv in "$@"; do ros2 param set /pure_pursuit ${kv%=*} ${kv#*=} > /dev/null; done; }
# The sim loads the INSTALLED raceline, which can be older than src/core/maps: keep a copy for the
# website and take the reset poses from it ("x y yaw": first point, and the widest point of the track).
cp "$(ros2 pkg prefix core)/share/core/maps/avz2/plans/min_curve.csv" "$OUT/raceline.csv"
POSES=$(python3 - "$OUT/raceline.csv" <<'PY'
import sys, math, numpy as np
r = np.genfromtxt(sys.argv[1], delimiter=',', names=True)[:-1]       # last row repeats the first
def pose(i):
    j = (i + 1) % len(r)
    return f"{r['x_m'][i]:.4f} {r['y_m'][i]:.4f} {math.atan2(r['y_m'][j] - r['y_m'][i], r['x_m'][j] - r['x_m'][i]):.4f}"
print(pose(0)); print(pose(int(np.argmax(np.minimum(r['d_left'], r['d_right'])))))
PY
)
START=$(sed -n 1p <<< "$POSES"); WIDE=$(sed -n 2p <<< "$POSES")

tuning() {
log "sim with pure pursuit"; sim pp:=true
rm -f "$OUT/autotune.csv"                                   # the autotuner appends: the site shows one run
python3 "$TOOLS/record.py" "$OUT/autotune_path.csv" 600 & REC=$!
sed -e 's/^trials: 10/trials: 8/' -e "s#^results: .*#results: $OUT/autotune.csv#" \
  ~/ws/install/real_car/share/real_car/config/autotune.yaml > "$OUT/autotune.yaml"
ros2 run real_car autotune "$OUT/autotune.yaml" > "$OUT/autotune.log" 2>&1
kill $REC; log "autotune done"
stop_sim
}

laps() {
log "sim with pure pursuit: safe and fast laps"; sim pp:=true
set_pp speed_scale=0.3 v_max=1.0 l1_m=0.3 l1_q=0.6
python3 "$TOOLS/record.py" "$OUT/pp_safe.csv" 58 & REC=$!; sleep 1.5; pose $START; wait $REC; log "safe laps done"
BEST=$(python3 - "$OUT/autotune.csv" <<'PY'
import csv, sys
rows = [r for r in csv.DictReader(open(sys.argv[1])) if r['crashed'] == 'False']
b = min(rows, key=lambda r: float(r['J']))
print(' '.join(f'{k}={b[k]}' for k in ('speed_scale', 'l1_m', 'l1_q', 'v_max')))
PY
)
log "best trial: $BEST"; set_pp $BEST
python3 "$TOOLS/record.py" "$OUT/pp_fast.csv" 24 & REC=$!; sleep 1.5; pose $START; wait $REC; log "fast laps done"
stop_sim
}

sweep() {
log "sim without pure pursuit: steering sweep"; sim pp:=false
echo "cmd,real,samples" > "$OUT/measure.csv"
python3 "$TOOLS/record.py" "$OUT/measure_path.csv" 200 & REC=$!
for steer in -0.5 -0.4 -0.3 -0.2 -0.1 0.0 0.1 0.2 0.3 0.4 0.5; do
  pose $WIDE; sleep 1.5
  timeout 8 ros2 run real_car measure --ros-args -p wheelbase:=0.307 -p steer:=$steer -p speed:=0.6 \
    -r /teleop:=/drive -r /odom:=/sim/ground_truth/odom > "$OUT/measure_$steer.log" 2>&1 & MEAS=$!
  sleep 3.5                                   # let measure start and find /joy before RB goes down
  python3 "$TOOLS/fake_rb_imu.py" 3.0; wait $MEAS
  line=$(grep "rad -> real" "$OUT/measure_$steer.log" | tail -1)   # plain "real" also matches real_car in tracebacks
  real=$(echo "$line" | sed -n 's/.*real \([-+0-9.]*\) rad (median of \([0-9]*\)).*/\1,\2/p')
  echo "$steer,${real:-nan,0}" >> "$OUT/measure.csv"; log "steer $steer -> ${real:-none}"
done
kill $REC; stop_sim
}

case "${1:-all}" in tuning) tuning ;; laps) laps ;; sweep) sweep ;; *) tuning; laps; sweep ;; esac
ros2 daemon stop > /dev/null 2>&1
log "done: ${1:-all}"
