# -*- coding: utf-8 -*-
"""
q_runs_check.py -- run-mean discharge of R0001-R0036 from the upper-basin logs, and a check of the log files.

Purpose: decide whether the added inflow runs R0025-R0036 can be treated as the same flow levels as
R0001-R0012 (see discharge_R0001-R0036.md for the conclusions and wording).

Input : <raw>/R00xx/*.csv  (upper-basin logger: UTF-16, tab separated, No. / Date / mm:ss.s / depth mm, 0.3 s).
        Inflow records run 30 -> 100 mm, outflow records 100 -> 30 mm.
Output: printed tables (and optionally a CSV with --out).

Definitions
- Q55  : 5.7918 m^2 * 45 mm / T(55->100). The 55 mm crossing is where the 30 s moving average passes
         54.5 mm (the reading flickers between 54 and 55); the 100 mm end is the first reading of 100.
- Q30  : 5.7918 m^2 * 70 mm / T(30->100), T = length of the record up to the first 100 reading
         (same definition as paper 1, Q_run = A dh / T_run).
- dev  : deviation from nominal Q (0.25 / 0.50 / 0.75 L/s). The nominal Q is defined from 6.0 m^2, but a
         percentage deviation of dh/dt does not depend on the area.
- dip  : minimum of the dwell-time discharge (5 mm windows) relative to nominal, and its depth.

Pure Python (no numpy) so it runs on any machine with Python 3.
Usage: python q_runs_check.py S:/koshiba/raw [--out q_runs.csv]
"""
import glob
import hashlib
import os
import sys

A_TRUE = 5.7918            # measured inner plan area [m^2]
NOMINAL = {0: 0.25, 1: 0.50, 2: 0.75}


def nominal_q(run):
    return NOMINAL[((run - 1) % 12) // 4]


def read_log(path):
    """Upper-basin log -> (t_s, h_mm, date_str, body_rows). The minutes field wraps at the hour."""
    lines = open(path, "rb").read().decode("utf-16").splitlines()[1:]
    t, h, rows, off, prev = [], [], [], 0.0, None
    for ln in lines:
        c = ln.split("\t")
        if len(c) < 4 or not c[3].strip():
            continue
        try:
            mm, ss = c[2].split(":")
            sec = int(mm) * 60 + float(ss)
            val = float(c[3])
        except ValueError:
            continue
        if prev is not None and sec + off < prev - 1000:
            off += 3600.0
        prev = sec + off
        t.append(sec + off)
        h.append(val)
        rows.append(c)
    return t, h, rows[0][1], rows


def moving_mean(t, h, width_s):
    out, lo, hi, s, n = [], 0, 0, 0.0, len(t)
    for i in range(n):
        while hi < n and t[hi] <= t[i] + width_s / 2:
            s += h[hi]
            hi += 1
        while t[lo] < t[i] - width_s / 2:
            s -= h[lo]
            lo += 1
        out.append(s / (hi - lo))
    return out


def first_time(t, h, cond):
    for a, b in zip(t, h):
        if cond(b):
            return a
    return None


def dwell_dip(t, h, inflow, nom):
    """Minimum dwell-time discharge over 5 mm windows between 30 and 100 mm -> (ratio to nominal, depth)."""
    best = (9.9, None)
    for lo in range(30, 100, 5):
        sel = [a for a, b in zip(t, h) if lo <= b < lo + 5]
        if len(sel) < 2:
            continue
        q = A_TRUE * 5 / (sel[-1] - sel[0]) if sel[-1] > sel[0] else 9.9
        if q / nom < best[0]:
            best = (q / nom, lo + 2.5)
    return best


def changes_per_min(t, h, lo, hi):
    sel = [(a, b) for a, b in zip(t, h) if lo <= b <= hi]
    if len(sel) < 2:
        return float("nan")
    n = sum(1 for (a, b), (c, d) in zip(sel, sel[1:]) if b != d)
    return n / ((sel[-1][0] - sel[0][0]) / 60)


def analyse(raw_dir):
    res = []
    for run in range(1, 37):
        files = sorted(glob.glob(os.path.join(raw_dir, "R%04d" % run, "*.csv")))
        t, h, date, rows = read_log(files[0])
        inflow = h[-1] > h[0]
        nom = nominal_q(run)
        hs = moving_mean(t, h, 30.0)
        if inflow:
            t100 = first_time(t, h, lambda v: v >= 100)
            t55 = first_time(t, hs, lambda v: v >= 54.5)
            T30 = t100 - t[0]
            T55 = t100 - t55
            T3055 = t55 - t[0]
        else:
            t100 = t[0]
            t55 = first_time(t, hs, lambda v: v <= 54.5)
            t30 = first_time(t, h, lambda v: v <= 30)
            T30 = t30 - t100
            T55 = t55 - t100
            T3055 = t30 - t55
        q30 = A_TRUE * 70 / T30
        q55 = A_TRUE * 45 / T55
        q3055 = A_TRUE * 25 / T3055
        dip, dip_depth = dwell_dip(t, h, inflow, nom)
        res.append(dict(
            run="R%04d" % run, date=date, mode="inflow" if inflow else "outflow", nominal_Lps=nom,
            file=os.path.basename(files[0]), n_files=len(files),
            T55_s=round(T55, 1), Q55_Lps=round(q55, 4), dev55_pct=round((q55 * 6.0 / A_TRUE / nom - 1) * 100, 1),
            T30_s=round(T30, 1), Q30_Lps=round(q30, 4), Q30_over_nom=round(q30 / nom, 3),
            dev30to55_pct=round((q3055 * 6.0 / A_TRUE / nom - 1) * 100, 1),
            share55=round(T55 / T30, 3),
            dip_over_nom=round(dip, 2), dip_depth_mm=dip_depth,
            changes_per_min_32_42=round(changes_per_min(t, h, 32, 42), 1),
            sha=hashlib.md5("\n".join(r[2] + "," + r[3] for r in rows).encode()).hexdigest(),
            max_gap_s=round(max(b - a for a, b in zip(t, t[1:])), 2),
            notes=" ".join(x for r in rows[:1] for x in r[4:] if x.strip())[:30]))
    return res


def spread(values):
    return (max(values) - min(values)) / (sum(values) / len(values)) * 100


def main():
    raw_dir = sys.argv[1]
    res = analyse(raw_dir)
    print("run    date        mode  T55_s  Q55   dev55%  T30_s   Q30   Q30/nom  dev30-55%  share55  dip(depth)  chg/min32-42")
    for r in res:
        print("%s %-10s %-4s %6.1f %.3f %+6.1f %7.1f %.3f  %.2f   %+6.1f    %.3f   %.2f(%s)  %5.1f" % (
            r["run"], r["date"], r["mode"][:3], r["T55_s"], r["Q55_Lps"], r["dev55_pct"], r["T30_s"], r["Q30_Lps"],
            r["Q30_over_nom"], r["dev30to55_pct"], r["share55"], r["dip_over_nom"], r["dip_depth_mm"],
            r["changes_per_min_32_42"]))

    print("\nInflow, by level: range and spread ((max-min)/mean) of Q55 and Q30 [L/s]")
    for lvl, nom in enumerate((0.25, 0.50, 0.75)):
        first = [r for r in res if int(r["run"][1:]) <= 12 and r["nominal_Lps"] == nom]
        added = [r for r in res if int(r["run"][1:]) >= 25 and r["nominal_Lps"] == nom]
        for key in ("Q55_Lps", "Q30_Lps"):
            a = [r[key] for r in first]
            b = [r[key] for r in added]
            print("  %.2f %-7s R0001-12 %.3f-%.3f (%4.1f%%)  R0025-36 %.3f-%.3f (%4.1f%%)  all 8 %4.1f%%" % (
                nom, key[:3], min(a), max(a), spread(a), min(b), max(b), spread(b), spread(a + b)))

    print("\nFile checks")
    sigs = {}
    for r in res:
        if r["sha"] in sigs:
            print("  IDENTICAL data: %s and %s" % (sigs[r["sha"]], r["run"]))
        sigs[r["sha"]] = r["run"]
        if r["file"] != "waterlevel.csv" or r["n_files"] != 1:
            print("  %s: file name %s (%d csv files)" % (r["run"], r["file"], r["n_files"]))
        if r["max_gap_s"] > 2:
            print("  %s: gap of %.1f s in the log" % (r["run"], r["max_gap_s"]))
    print("  (no other issues printed = no duplicate logs, single csv, no gaps > 2 s)")

    if "--out" in sys.argv:
        import csv
        path = sys.argv[sys.argv.index("--out") + 1]
        keys = [k for k in res[0] if k != "sha"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(res)
        print("wrote", path)


if __name__ == "__main__":
    main()
