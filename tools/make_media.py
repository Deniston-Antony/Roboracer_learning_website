"""Turn the recorded sim runs (data/raw/*.csv, from record_sim.sh) into the website's media:
    data/site-data.js            chart data (window.SITE)
    media/pp_lap.mp4             pure pursuit, real-car settings, with the lookahead drawn
    media/ghost_race.mp4         real-car settings against the best autotuner trial
    media/autotune_trials.mp4    every autotuner trial, crash or finish
    media/steering_sweep.png     the circles of the steering sweep
Runs on the host:  python3 tools/make_media.py [path/to/racinglab_ws26_msd]
Needs numpy, matplotlib and OpenCV (its FFmpeg backend writes H.264)."""
import csv
import json
import math
import os
import sys

import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle, Polygon

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STACK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SITE, '..', '02_RacingLab', 'racinglab_ws26_msd')
MAP = os.path.join(STACK, 'src', 'core', 'maps', 'avz2')
RAW = os.path.join(SITE, 'data', 'raw')
MEDIA = os.path.join(SITE, 'media')
FPS, W, H = 25, 1280, 720
BG, PANEL, INK, MUTE, ACC, BLUE, ORANGE, RED = '#0d1219', '#161c27', '#ebe9e3', '#a6acb6', '#ec7a34', '#338ced', '#e76624', '#dc3c3d'
L_SIM = 0.307                      # sim wheelbase lf + lr


def read(name):
    with open(os.path.join(RAW, name)) as f:
        rows = list(csv.DictReader(f))
    return {k: np.array([float(r[k]) if r[k] not in ('', 'nan') else np.nan for r in rows]) for k in rows[0]}


# ---------- track ----------
# The raceline the sim loaded (record_sim.sh copies the installed one: it can be older than the one in src/).
RL = os.path.join(RAW, 'raceline.csv')
RL = RL if os.path.exists(RL) else os.path.join(MAP, 'plans', 'min_curve.csv')
rl = np.genfromtxt(RL, delimiter=',', names=True)[:-1]   # last row repeats the first
tx, ty = rl['x_m'], rl['y_m']
hd = np.arctan2(np.gradient(np.r_[ty, ty[:1]])[:-1], np.gradient(np.r_[tx, tx[:1]])[:-1])
nx, ny = -np.sin(hd), np.cos(hd)                                     # left normal
track = dict(x=tx, y=ty, s=rl['s_m'], vx=rl['vx_mps'],
             lx=tx + nx * rl['d_left'], ly=ty + ny * rl['d_left'], rx=tx - nx * rl['d_right'], ry=ty - ny * rl['d_right'])
LENGTH = float(rl['s_m'][-1] + np.hypot(tx[0] - tx[-1], ty[0] - ty[-1]))

meta = yaml.safe_load(open(os.path.join(MAP, 'avz2.yaml')))
img = cv2.imread(os.path.join(MAP, meta['image']), cv2.IMREAD_GRAYSCALE)
res, (ox, oy, _) = meta['resolution'], meta['origin']
extent = [ox, ox + img.shape[1] * res, oy, oy + img.shape[0] * res]
shade = np.full(img.shape + (3,), 0.0)
shade[img > 250] = matplotlib.colors.to_rgb(PANEL)                  # free
shade[(img <= 250) & (img > 100)] = matplotlib.colors.to_rgb(BG)   # unknown
shade[img <= 100] = matplotlib.colors.to_rgb('#7d8696')             # walls
VIEW = [min(track['lx'].min(), track['rx'].min()) - .5, max(track['lx'].max(), track['rx'].max()) + .5,
        min(track['ly'].min(), track['ry'].min()) - .5, max(track['ly'].max(), track['ry'].max()) + .5]


def laps_from(s, t, settle=1.5):
    """Start-line crossings (s jumps from about LENGTH back to 0 after the car passed the middle of
    the track) and the flying laps between them. t starts at the reset; for `settle` s after it the
    Frenet s still holds the value from before the teleport, so that part is skipped."""
    cross, halfway = [], False
    for i in range(1, len(s)):
        if t[i] < settle:
            continue
        halfway |= 0.4 * LENGTH < s[i] < 0.6 * LENGTH
        if halfway and s[i - 1] - s[i] > LENGTH / 2:
            cross.append(i)
            halfway = False
    return cross, [t[b] - t[a] for a, b in zip(cross, cross[1:])]


def lookahead(x, y, v, m=0.3, q=0.6):
    """The pure pursuit target the controller picks: first raceline point at least L1 ahead."""
    rel = np.c_[tx - x, ty - y]
    i = int(np.argmin(np.hypot(*rel.T)))
    ahead = np.roll(rel, -i, axis=0)
    l1 = m * max(v, 0) + q
    j = int(np.argmax(np.hypot(*ahead.T) >= l1))
    return l1, x + ahead[j, 0], y + ahead[j, 1]


# ---------- drawing ----------
def canvas(title, subtitle):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.0, 0.0, 0.66, 1.0])
    ax.set_facecolor(BG)
    ax.imshow(shade, extent=extent, origin='upper', interpolation='nearest')
    ax.plot(np.r_[tx, tx[:1]], np.r_[ty, ty[:1]], color=MUTE, lw=0.8, ls=(0, (4, 4)), alpha=.6)
    ax.set_xlim(VIEW[:2]); ax.set_ylim(VIEW[2:]); ax.set_aspect('equal'); ax.axis('off')
    # the text column is about 380 px wide: titles break into lines, subtitle lines stay under ~40 characters
    fig.text(0.685, 0.93, title, color=INK, fontsize=20, fontweight='bold', va='top', linespacing=1.25)
    fig.text(0.685, 0.918 - 0.054 * (title.count('\n') + 1), subtitle, color=MUTE, fontsize=12, va='top', linespacing=1.5)
    return fig, ax


def car_patch(ax, colour):
    p = Polygon(np.zeros((4, 2)), closed=True, fc=colour, ec=BG, lw=1.5, zorder=6)
    ax.add_patch(p)
    return p


def place(p, x, y, yaw, length=0.50, width=0.28, rear=0.08):
    c, s = math.cos(yaw), math.sin(yaw)
    pts = np.array([[-rear, -width / 2], [length - rear, -width / 2], [length - rear, width / 2], [-rear, width / 2]])
    p.set_xy(np.c_[x + pts[:, 0] * c - pts[:, 1] * s, y + pts[:, 0] * s + pts[:, 1] * c])


def frames_to_mp4(name, fig, n, update):
    path = os.path.join(MEDIA, name)
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'avc1'), FPS, (W, H))
    for k in range(n):
        update(k)
        fig.canvas.draw()
        rgb = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
        out.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        if k == n // 2:
            cv2.imwrite(path.replace('.mp4', '.jpg'), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    out.release()
    plt.close(fig)
    print(f'{name}: {n} frames, {os.path.getsize(path) / 1e6:.1f} MB')


def at(run, t):
    i = min(int(np.searchsorted(run['t'], t)), len(run['t']) - 1)
    return i


# ---------- data ----------
def segments(run):
    """Number the runs between resets again. The recorder can miss an /initialpose
    message, so a reset is also a position jump of more than 0.5 m between two samples.
    Events less than 1 s apart are one reset; it starts at the jump if there is one."""
    jump = np.r_[False, np.hypot(np.diff(run['x']), np.diff(run['y'])) > 0.5]
    msg = np.r_[False, np.diff(run['trial']) > 0]
    events = np.where(jump | msg)[0]
    starts = []
    for i in events:
        if starts and run['t'][i] - run['t'][starts[-1][-1]] < 1.0:
            starts[-1].append(i)
        else:
            starts.append([i])
    seg = np.zeros(len(run['t']), int)
    for group in starts:
        first = next((i for i in group if jump[i]), group[0])
        seg[first:] += 1
    run['trial'] = seg
    return run


def from_reset(run):
    """Keep the rows after the first reset to the start line, with t from 0 at the reset."""
    keep = run['trial'] >= 1
    out = {k: v[keep] for k, v in run.items()}
    out['t'] = out['t'] - out['t'][0]
    return out


safe, fast = (from_reset(segments(read(n))) for n in ('pp_safe.csv', 'pp_fast.csv'))
tune_path = segments(read('autotune_path.csv'))
with open(os.path.join(RAW, 'autotune.csv')) as f:
    trials = list(csv.DictReader(f))
with open(os.path.join(RAW, 'measure.csv')) as f:
    sweep = [r for r in csv.DictReader(f)]
mpath = segments(read('measure_path.csv'))
best = min((r for r in trials if r['crashed'] == 'False'), key=lambda r: float(r['J']))


def end_s(k):
    """Track position s where trial k last moved: the crash point for a crashed trial."""
    i = np.where(tune_path['trial'] == k)[0]
    moving = i[tune_path['v'][i] > 0.2]
    return round(float(tune_path['s'][moving[-1] if len(moving) else i[-1]]), 1)


def flying_lap(run):
    cross, laps = laps_from(run['s'], run['t'])
    a, b = cross[0], cross[1]
    return laps, dict(s=np.round(run['s'][a + 1:b], 3).tolist(), d=np.round(run['d'][a + 1:b] * 100, 2).tolist(),
                      v=np.round(run['v'][a + 1:b], 3).tolist(), cmd=np.round(run['cmd_v'][a + 1:b], 3).tolist())


safe_laps, safe_lap = flying_lap(safe)
fast_laps, fast_lap = flying_lap(fast)
site = {
    'track': {k: np.round(v, 3).tolist() for k, v in track.items()} | {'length': round(LENGTH, 3)},
    'pp': {'safe': {'laps': np.round(safe_laps, 2).tolist(), 'lap': safe_lap,
                    'params': {'speed_scale': 0.3, 'v_max': 1.0, 'l1_m': 0.3, 'l1_q': 0.6}},
           'fast': {'laps': np.round(fast_laps, 2).tolist(), 'lap': fast_lap,
                    'params': {k: round(float(best[k]), 3) for k in ('speed_scale', 'l1_m', 'l1_q', 'v_max')}}},
    'tune': [{'trial': int(r['trial']), 'speed_scale': float(r['speed_scale']), 'l1_m': float(r['l1_m']),
              'l1_q': float(r['l1_q']), 'laps': [float(x) for x in r['lap_times'].split()],
              'crashed': r['crashed'] == 'True', 'J': float(r['J']), 'end_s': end_s(k + 1)}
             for k, r in enumerate(trials)],
    'measure': [{'cmd': float(r['cmd']), 'real': float(r['real']), 'n': int(r['samples'])} for r in sweep],
}
with open(os.path.join(SITE, 'data', 'site-data.js'), 'w') as f:
    f.write('// generated by tools/make_media.py from data/raw/*.csv; do not edit\nwindow.SITE = ')
    json.dump(site, f, separators=(',', ':'))
    f.write(';\n')
print('safe laps', safe_laps, 'fast laps', fast_laps, 'best', best['trial'], best['J'])

# ---------- video 1: pure pursuit with the lookahead ----------
fig, ax = canvas('Pure pursuit,\nreal-car settings',
                 'speed: raceline x 0.3, at most 1.0 m/s\nL1 = 0.3 v + 0.6 m\nshown 2x real time')
car = car_patch(ax, ACC)
trail = LineCollection([], cmap='Blues', norm=plt.Normalize(0, 1.2), linewidths=3, zorder=4)
ax.add_collection(trail)
circ = Circle((0, 0), 1, fill=False, ec=INK, lw=1, ls=(0, (3, 3)), zorder=5)
ax.add_patch(circ)
aim, = ax.plot([], [], color=INK, lw=1.2, zorder=5)
tgt, = ax.plot([], [], 'o', ms=9, mfc=ACC, mec=BG, mew=2, zorder=7)
hud = fig.text(0.685, 0.62, '', color=INK, fontsize=15, va='top', family='monospace', linespacing=1.9)
fig.text(0.685, 0.16, 'dashed circle: lookahead L1\ndot: the raceline point it steers to\ntrail: driven path, darker = faster',
         color=MUTE, fontsize=12, va='top', linespacing=1.6)
run, T = safe, safe['t'][-1]
run_cross, _ = laps_from(run['s'], run['t'])


def upd1(k):
    t = k * 2 / FPS
    i = at(run, t)
    x, y, yaw, v = run['x'][i], run['y'][i], run['yaw'][i], run['v'][i]
    place(car, x, y, yaw)
    lo = at(run, t - 12)
    pts = np.c_[run['x'][lo:i + 1], run['y'][lo:i + 1]]
    trail.set_segments(np.stack([pts[:-1], pts[1:]], 1) if len(pts) > 1 else [])
    trail.set_array(run['v'][lo:i])
    l1, gx, gy = lookahead(x, y, v)
    circ.center, circ.radius = (x, y), l1
    aim.set_data([x, gx], [y, gy]); tgt.set_data([gx], [gy])
    lap = 1 + sum(1 for j in run_cross if j <= i)
    hud.set_text(f'time      {t:5.1f} s\nlap       {lap}\nspeed     {v:5.2f} m/s\nsteering  {run["steer"][i]:+5.2f} rad\n'
                 f'offset d  {run["d"][i] * 100:+5.1f} cm\nL1        {l1:5.2f} m')


frames_to_mp4('pp_lap.mp4', fig, int(T / 2 * FPS), upd1)

# ---------- video 2: ghost race ----------
fig, ax = canvas('Real-car settings\nvs autotuned',
                 f'blue: speed_scale 0.3, v_max 1.0 m/s\norange: best trial, speed_scale {float(best["speed_scale"]):.2f},\n'
                 f'L1 = {float(best["l1_m"]):.2f} v + {float(best["l1_q"]):.2f} m  (real time)')
cars = [(safe, car_patch(ax, BLUE)), (fast, car_patch(ax, ORANGE))]
trails = []
for run, colour in ((safe, BLUE), (fast, ORANGE)):
    ln, = ax.plot([], [], color=colour, lw=2.5, alpha=.85, zorder=4)
    trails.append(ln)
hud = fig.text(0.685, 0.64, '', color=INK, fontsize=15, va='top', family='monospace', linespacing=1.9)
T = min(safe['t'][-1], fast['t'][-1])


def upd2(k):
    t = k / FPS
    lines = [f'time {t:5.1f} s', '']
    for (run, patch), ln, name in zip(cars, trails, ('blue  ', 'orange')):
        i = at(run, t)
        place(patch, run['x'][i], run['y'][i], run['yaw'][i])
        lo = at(run, t - 3)
        ln.set_data(run['x'][lo:i + 1], run['y'][lo:i + 1])
        lap = 1 + sum(1 for j in laps_from(run['s'], run['t'])[0] if j <= i)
        lines.append(f'{name} {run["v"][i]:4.1f} m/s   lap {lap}')
    hud.set_text('\n'.join(lines))


frames_to_mp4('ghost_race.mp4', fig, int(T * FPS), upd2)

# ---------- video 3: autotuner trials ----------
fig, ax = canvas(f'Autotuner, {len(trials)} trials', 'set parameters, reset, 2 laps, score J\nshown 4x real time')
car = car_patch(ax, ACC)
path_ln, = ax.plot([], [], color=BLUE, lw=2.5, zorder=4)
cross, = ax.plot([], [], 'x', ms=22, mew=4, color=RED, zorder=8)
hud = fig.text(0.685, 0.74, '', color=INK, fontsize=15, va='top', family='monospace', linespacing=1.9)
plan = []                                   # (trial row, index range, hold frames)
for k, row in enumerate(trials):
    idx = np.where(tune_path['trial'] == k + 1)[0]
    plan.append((row, idx))
frames = []
for row, idx in plan:
    t0, t1 = tune_path['t'][idx[0]], tune_path['t'][idx[-1]]
    n = int((t1 - t0) / 4 * FPS)
    frames += [(row, idx, f / max(n - 1, 1)) for f in range(n)] + [(row, idx, 1.0)] * int(1.2 * FPS)


def upd3(k):
    row, idx, frac = frames[k]
    j = idx[0] + int(frac * (len(idx) - 1))
    place(car, tune_path['x'][j], tune_path['y'][j], tune_path['yaw'][j])
    path_ln.set_data(tune_path['x'][idx[0]:j + 1], tune_path['y'][idx[0]:j + 1])
    crashed = row['crashed'] == 'True'
    path_ln.set_color(RED if crashed and frac >= 1 else BLUE)
    cross.set_data(([tune_path['x'][j]], [tune_path['y'][j]]) if crashed and frac >= 1 else ([], []))
    res = ('CRASH  J ' + row['J']) if crashed else ('laps ' + ', '.join(row['lap_times'].split()) + f' s\nJ {row["J"]}')
    hud.set_text(f'trial {int(row["trial"]) + 1} of {len(trials)}\n\nspeed_scale {float(row["speed_scale"]):.2f}\n'
                 f'l1_m        {float(row["l1_m"]):.2f}\nl1_q        {float(row["l1_q"]):.2f}\n\n'
                 + (res if frac >= 1 else 'driving ...'))


frames_to_mp4('autotune_trials.mp4', fig, len(frames), upd3)

# ---------- image: steering sweep circles ----------
fig, ax = canvas('Steering sweep\nwith measure.py', 'one arc per commanded angle,\nall from the same pose\n'
                 'blue: left (+)   red: right (-)   grey: 0')
cmap = matplotlib.colors.LinearSegmentedColormap.from_list('div', [RED, '#6b7280', BLUE])
for k, r in enumerate(sweep):
    idx = np.where(mpath['trial'] == k + 1)[0]
    if len(idx) == 0:
        continue
    c = float(r['cmd'])
    ax.plot(mpath['x'][idx], mpath['y'][idx], color=cmap((c + 0.5) / 1.0), lw=2.5, zorder=4)
xs = np.r_[mpath['x']][mpath['trial'] > 0]
ys = np.r_[mpath['y']][mpath['trial'] > 0]
ax.set_xlim(xs.min() - 1.0, xs.max() + 1.0); ax.set_ylim(ys.min() - 1.0, ys.max() + 1.0)
real = lambda r: 'no reading' if r['real'] in ('', 'nan') else f'{float(r["real"]):+.3f} rad'
fig.text(0.685, 0.62, '\n'.join(f'cmd {float(r["cmd"]):+.1f} -> real {real(r)}' for r in sweep),
         color=INK, fontsize=13, va='top', family='monospace', linespacing=1.55)
fig.savefig(os.path.join(MEDIA, 'steering_sweep.png'), facecolor=BG)
plt.close(fig)
print('steering_sweep.png written')
