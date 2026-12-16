# LamaRRacing project site

Static website for the LamaRRacing Roboracer (F1TENTH) final project, Uni Bonn Racing Lab, winter term 2026/27.
Plain HTML, CSS and JavaScript: no build step and no external scripts, so it works on GitHub Pages, GitLab Pages or straight from disk.

| Page | Content |
|---|---|
| `index.html` | overview: the pipeline, who builds what, timeline, status |
| `plan.html` | the 14 Dec plan review: fixes, brief check, hours, pros and cons |
| `tasks.html` | Deniston's tasks: autotuner, evaluation tools, real-car tooling |
| `week1.html` | the `real_car` package: how each tool works, with sim videos and charts |
| `run.html` | step-by-step run guide, checklist, troubleshooting |

Light and dark theme: the button in the top bar, otherwise the system setting.

## Where the numbers come from

All videos, charts and the steering sweep come from simulator runs on the avz2 map (16 Dec 2026):

- `tools/record_sim.sh` runs inside the lab's `larace_lab` container on a private ROS_DOMAIN_ID (77) and records
  8 autotuner trials, two pure pursuit runs and a steering sweep into CSV files (`data/raw/`).
- `tools/make_media.py` turns them into `data/site-data.js` (chart data), `media/*.mp4` and `media/steering_sweep.png`.
  It needs numpy, matplotlib and OpenCV with its FFmpeg backend (the system `python3-opencv` works;
  a project venv without OpenCV does not).

```bash
docker exec larace_lab mkdir -p /tmp/rc_site
docker cp tools/. larace_lab:/tmp/rc_site/tools                # the /. copies the contents, also over an older copy
docker exec larace_lab bash /tmp/rc_site/tools/record_sim.sh   # tuning, laps, sweep: about 8 minutes
# one phase only: ... record_sim.sh tuning | laps | sweep     other folder: OUT=/tmp/rc_site/out2 ...
docker cp larace_lab:/tmp/rc_site/out/. data/raw/
rm data/raw/sim_*.log data/raw/measure_*.log                   # these logs hold home-folder paths
/usr/bin/python3 tools/make_media.py /path/to/racinglab_ws26_msd
```

A reset is a `/initialpose` message. `make_media.py` splits the runs at the message or at the
position jump it causes, whichever it sees, so a message the recorder missed does not shift a run.
