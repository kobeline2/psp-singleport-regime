# rv96_outflow_overlay_all.py -- 2026-12-25 (read-only on the rectified frames).
# Outflow R0013-R0024: overlay of two rectified frames 60 s apart (first = red, second = cyan), cropped to
# x = 0-1.2 m from the port wall. One sheet at logger depth 80 mm (port submerged), one at 40 mm (port top exposed).
# Tracers that do not move look white. Usage: python -X utf8 rv96_outflow_overlay_all.py
import csv, numpy as np
from PIL import Image, ImageDraw
def ld(run, i):
    a = np.asarray(Image.open(f"H:/local/work/{run}/rectified_tif/img_{i:05d}.tif")).astype(float)
    return a.mean(2) if a.ndim == 3 else a
def norm(x):
    lo, hi = np.percentile(x, [1, 99.7]); return np.clip((x - lo) / (hi - lo), 0, 1)
def panel(run, h_target):
    fm = list(csv.DictReader(open(f"H:/local/derived/metrics/{run}/frame_metrics.csv", encoding="utf-8-sig")))
    h = np.array([float(r["depth_m"]) for r in fm]); t = np.array([float(r["time_s"]) for r in fm])
    i = int(np.argmax(h <= h_target)); j = int(np.argmin(np.abs(t - (t[i] + 60))))
    P = norm(ld(run, i + 1))[:, :610]; Q = norm(ld(run, j + 1))[:, :610]
    im = Image.fromarray((np.dstack([P, Q, Q]) * 255).astype(np.uint8)).resize((305, 500))
    ImageDraw.Draw(im).text((6, 4), f"{run}  {h[i]*1000:.0f}->{h[j]*1000:.0f} mm", fill=(255, 255, 0))
    return im
runs = [f"R{n:04d}" for n in range(13, 25)]
for h_target, name in [(0.080, "out/outflow_overlay_all_h80.png"), (0.040, "out/outflow_overlay_all_h40.png")]:
    sheet = Image.new("RGB", (305 * 6, 500 * 2))
    for k, run in enumerate(runs):
        sheet.paste(panel(run, h_target), (305 * (k % 6), 500 * (k // 6)))
    sheet.save(name)
