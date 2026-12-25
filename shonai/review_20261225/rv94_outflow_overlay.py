# rv94_outflow_overlay.py -- 2026-12-25 quick check (read-only on the rectified frames).
# Overlay two rectified outflow frames 60 s apart (first = red, second = cyan). Tracers that do not move look white.
# Usage: python -X utf8 rv94_outflow_overlay.py  (writes two PNG files into ./out)
from PIL import Image
import numpy as np
d = "H:/local/work/R0021/rectified_tif/"          # R0021 = outflow high, frames every 0.3337 s
def ld(i):
    a = np.asarray(Image.open(d + f"img_{i:05d}.tif")).astype(float)
    return a.mean(2) if a.ndim == 3 else a
def norm(x):
    lo, hi = np.percentile(x, [1, 99.7]); return np.clip((x - lo) / (hi - lo), 0, 1)
def comp(i, j, name, x0=0, x1=760):               # x 0-760 px = 0-1.5 m from the port wall
    P = norm(ld(i))[:, x0:x1]; Q = norm(ld(j))[:, x0:x1]
    Image.fromarray((np.dstack([P, Q, Q]) * 255).astype(np.uint8)).save(name)
comp(300, 480, "out/outflow_overlay_R0021_t100_t160.png")     # logger depth 85 -> 76 mm (port submerged)
comp(1500, 1680, "out/outflow_overlay_R0021_t500_t560.png")   # logger depth 40 -> 33 mm (port top above water)
