# -*- coding: utf-8 -*-
"""
start_rotation_frames.py -- extract gray frames for start_rotation_check.m.

For each run: 11 frames 2 s apart at the start of the video (0-20 s, depth 30 mm), at 120-140 s and over the
last ~25 s. The videos (piv_before.MP4 = untrimmed camera file, or piv.MP4 when no untrimmed file exists)
start at about 30 mm, so they do not show the water before the fill restarts.

Needs ffmpeg / ffprobe on the path. Pure Python otherwise.
Usage: python start_rotation_frames.py S:/koshiba/raw local/work/rotation_frames
"""
import os
import subprocess
import sys

RUNS = {3: "piv_before.MP4", 4: "piv_before.MP4", 5: "piv_before.MP4", 6: "piv_before.MP4",
        7: "piv_before.MP4", 8: "piv.MP4", 12: "piv_before.MP4", 25: "piv_before.MP4", 27: "piv_before.MP4"}


def main():
    raw_dir, out_dir = sys.argv[1], sys.argv[2]
    for run, name in RUNS.items():
        path = os.path.join(raw_dir, "R%04d" % run, name)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                                   capture_output=True, text=True).stdout)
        frame_dir = os.path.join(out_dir, "R%04d" % run)
        os.makedirs(frame_dir, exist_ok=True)
        times = [2 * k for k in range(11)] + [120 + 2 * k for k in range(11)] + [dur - 25 + 2 * k for k in range(11)]
        for k, t in enumerate(times):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.2f" % t, "-i", path, "-frames:v", "1",
                            "-vf", "scale=1920:-1,format=gray", os.path.join(frame_dir, "f%02d.png" % k)], check=True)
        print("R%04d  %s  %.1f s" % (run, name, dur))


if __name__ == "__main__":
    main()
