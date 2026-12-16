# LamaRRacing project site

Local website for the LamaRRacing Roboracer (F1TENTH) final project, Uni Bonn Racing Lab, winter term 2026/27.
Plain HTML, CSS and JavaScript: no build step and no external scripts. Online it loads two Google fonts
(Inter, Space Grotesk); offline it uses the system font and everything else works the same.

## Run it

```bash
cd Roboracer_learning_website
python3 -m http.server 8000 --bind 127.0.0.1   # keep this terminal open while you browse
```

Then open http://localhost:8000 in a browser; stop the server with Ctrl-C.
Without a server, `xdg-open index.html` (Linux) or `open index.html` (macOS) also works.

## Pages

| Page | Content |
|---|---|
| `index.html` | overview: the pipeline, who builds what, timeline, status |
| `plan.html` | the plan (updated 15 Dec): fixes, brief check, week by week to the 19 Feb demo, hours, pros and cons |
| `tasks.html` | Deniston's tasks: autotuner, evaluation tools, real-car tooling, FTG fallback |
| `week1.html` | the `real_car` package: how each tool works, with sim videos and charts |
| `run.html` | step-by-step run guide, checklist, troubleshooting |

Light and dark theme: the button in the top bar, otherwise the system setting.

The videos (`media/`) and chart data (`data/site-data.js`) come from simulator runs on the avz2 map on 16 Dec 2026.
The scripts that recorded and rendered them are in commit `0929e86`
(`git checkout 0929e86 -- tools data/raw` brings them back).
