#!/usr/bin/env python3
"""expall.py -- read-only (2026-12-25). Runs on the WS.
All 12 inflow PIV runs (R0001-R0012), 10 s block means over the whole record (h 30-100 mm; shonai/review_20261215/rv10_extract_blocks.m,
copied to ~/jetcmp/blocks10/), reduced with the same functions as the CFD comparison (cmp132/piv132.py, w1std/pivw1.py, w1std/irot.py):
same PIV grid, same definitions. No CFD data are read. Purpose: fix the comparison targets for the flow-rate validation (Low, High)
and for Medium above 46 mm BEFORE those computations are run (cfd/shonai/plan_20261225_validation.md).

Per 10 s block: ls = <(x-xc) v - (y-yc) u> [cm2/s], I_rot = ls / <r |V|>, SI_half = (lu + ld) / (|lu| + |ld|) (lu, ld: the two halves in y),
mean surface speed, reattachment on the two side walls (pivw1.reatt2), jet centre / half-width / peak speed (jet_compare.jet_metrics).
Runs whose rotation at h >= 75 mm has the opposite sense to the CFD (ls > 0 in these coordinates) are mirrored in y (as R0008m in pivw1.py).
Formation, thresholds scaled with q = Q / b (1.33 q = 60 cm2/s at Medium, the value used so far):
  A  : |ls| >= 1.33 q and |SI_half| >= 0.8 in 2 consecutive 10 s blocks (CFD: 3 consecutive 5 s samples)
  B  : |ls| >= 1.33 q and |I_rot| >= thr for >= 60 s (thr 0.6; also 0.5)
Output (new files only): ~/scratch_noduct/val1225/exp_blocks.csv, exp_bands.csv, exp_formation.csv, exp_corr.csv, expall.npz
"""
import os, numpy as np, scipy.io as sio, warnings; warnings.filterwarnings("ignore")
exec(open(os.path.expanduser('~/scratch_noduct/cmp132/piv132.py')).read().split('\nF = {}')[0])   # jc, X, Y, x1, y1, XC, YC, up, dn, circ, centre
D = os.path.expanduser("~/jetcmp/blocks10/"); OUT = os.path.expanduser("~/scratch_noduct/val1225/")
RUNS = ["R%04d" % i for i in range(1, 13)]; LEVEL = dict(zip(RUNS, ["low"]*4 + ["medium"]*4 + ["high"]*4))
QN = dict(low=0.25e-3, medium=0.50e-3, high=0.75e-3); BP = 0.11
Q133 = {k: 1.33*v/BP*1e4 for k, v in QN.items()}                                    # cm2/s: 30.2, 60.5, 90.7
RR = np.hypot(X-XC, Y-YC)
BINS = [(a, a+4) for a in range(30, 102, 4)]
KEYS = ("ls", "ir", "sh", "lu", "ld", "spd", "reP", "reM", "yc06", "yc10", "yc15", "bh10", "ux10", "ux15")


def reatt2(U, top=True):
    u = np.nanmean(U[y1 > 1.862] if top else U[y1 < 0.10], 0); best = (0., np.nan); i = 1
    while i < len(u):
        if u[i-1] < 0 <= u[i]:
            j = i
            while j < len(u) and u[j] >= 0: j += 1
            if u[i:j].sum() > best[0]: best = (u[i:j].sum(), x1[i])
            i = j
        else: i += 1
    return best[1]


def samp(t, h, U, V):
    ok = np.isfinite(U) & np.isfinite(V); L = (X-XC)*V-(Y-YC)*U; S = np.hypot(U, V)
    ls = np.mean(L[ok])*1e4; ir = np.mean(L[ok])/np.mean((RR*S)[ok]); lu = np.mean(L[ok & up])*1e4; ld = np.mean(L[ok & dn])*1e4
    m = jc.jet_metrics(np.where(ok, S, np.nan), x1, y1)
    return dict(t=t, h=h, U=U, V=V, ls=ls, ir=ir, sh=(lu+ld)/(abs(lu)+abs(ld)), lu=lu, ld=ld, spd=np.nanmean(S)*1e3, reP=reatt2(U, True), reM=reatt2(U, False),
                yc06=(m["yc0.6"]-YC)*1e3, yc10=(m["yc1.0"]-YC)*1e3, yc15=(m["yc1.5"]-YC)*1e3, bh10=m["bh1.0"]*1e3, ux10=m["Ux1.0"]*1e3, ux15=m["Ux1.5"]*1e3, valid=ok.mean())


def crit_a(d, thr):
    ok = (abs(d["ls"]) >= thr) & (abs(d["sh"]) >= 0.8)
    for i in range(len(ok)-1):
        if ok[i] and ok[i+1] and d["t"][i+1]-d["t"][i] <= 11: return d["t"][i], d["h"][i], i == 0
    return None


def crit_b(d, thr, ir, T=60.):
    ok = (abs(d["ls"]) >= thr) & (abs(d["ir"]) >= ir); i = 0
    while i < len(ok):
        if ok[i]:
            j = i
            while j+1 < len(ok) and ok[j+1]: j += 1
            if d["t"][j]-d["t"][i]+10 >= T: return d["t"][i], d["h"][i], i == 0
            i = j+1
        else: i += 1
    return None


def cmp(a, b):   # as pivw1.cmp: speed correlation, vector correlation, rms vector difference / rms speed of a, mean speed ratio b / a
    ok = np.isfinite(a["S"]) & np.isfinite(b["S"]); sa, sb = a["S"][ok], b["S"][ok]; dv = np.hypot(a["U"]-b["U"], a["V"]-b["V"])[ok]
    return np.corrcoef(sa, sb)[0, 1], np.corrcoef(np.r_[a["U"][ok], a["V"][ok]], np.r_[b["U"][ok], b["V"][ok]])[0, 1], np.sqrt(np.mean(dv**2)/np.mean(sa**2)), sb.mean()/sa.mean()


os.makedirs(OUT, exist_ok=True)
F = {}; MIR = {}; SER = {}
for run in RUNS:
    m = sio.loadmat(D + run + "_blocks10.mat")
    assert m["x"].shape == X.shape and np.allclose(m["x"], X, atol=1e-6) and np.allclose(m["y"], Y, atol=1e-6), run + ": grid differs from the 5 s blocks"
    t = m["tB"].ravel(); h = m["hB"].ravel()*1000.; U, V = m["U"], m["V"]
    use = [b for b in range(len(t)) if np.isfinite(t[b]) and np.isfinite(h[b]) and np.mean(np.isfinite(U[:, :, b]) & np.isfinite(V[:, :, b])) >= 0.5]
    raw = [samp(t[b], h[b], U[:, :, b], V[:, :, b]) for b in use]
    deep = [r["ls"] for r in raw if r["h"] >= 75]; MIR[run] = bool(np.mean(deep) > 0)
    F[run] = [samp(r["t"], r["h"], r["U"][::-1, :], -r["V"][::-1, :]) for r in raw] if MIR[run] else raw
    SER[run] = {k: np.array([r[k] for r in F[run]], float) for k in ("t", "h", "valid") + KEYS}
    print(run, LEVEL[run], "blocks", len(raw), "h %.1f-%.1f mm" % (raw[0]["h"], raw[-1]["h"]), "mirrored" if MIR[run] else "as recorded",
          "valid fraction %.2f..%.2f" % (SER[run]["valid"].min(), SER[run]["valid"].max()), flush=True)

with open(OUT + "exp_blocks.csv", "w") as f:
    f.write("run_id,level,mirrored,t_s,h_mm," + ",".join(KEYS) + ",ls_over_q,valid\n")
    for run in RUNS:
        d = SER[run]; q = QN[LEVEL[run]]/BP*1e4
        for i in range(len(d["t"])):
            f.write("%s,%s,%d,%.2f,%.2f," % (run, LEVEL[run], MIR[run], d["t"][i], d["h"][i]) + ",".join("%.4g" % d[k][i] for k in KEYS) + ",%.4g,%.3f\n" % (d["ls"][i]/q, d["valid"][i]))

print("\n### formation (thresholds scaled with q). run | level | A | B thr 0.6 | B thr 0.5   ('*' = met in the first recorded block: the true onset is earlier)")
fm = lambda r: "none" if r is None else "%.0f s, %.1f mm%s" % (r[0], r[1], " *" if r[2] else "")
with open(OUT + "exp_formation.csv", "w") as f:
    f.write("run_id,level,mirrored,thr_cm2s,A_t_s,A_h_mm,A_at_start,B06_t_s,B06_h_mm,B06_at_start,B05_t_s,B05_h_mm,B05_at_start\n")
    for run in RUNS:
        d = SER[run]; thr = Q133[LEVEL[run]]; a = crit_a(d, thr); b6 = crit_b(d, thr, 0.6); b5 = crit_b(d, thr, 0.5)
        print(f"{run} | {LEVEL[run]:6s} | {fm(a)} | {fm(b6)} | {fm(b5)}")
        cell = lambda r: "nan,nan,0" if r is None else "%.1f,%.1f,%d" % r
        f.write("%s,%s,%d,%.1f,%s,%s,%s\n" % (run, LEVEL[run], MIR[run], thr, cell(a), cell(b6), cell(b5)))

BD = {}
with open(OUT + "exp_bands.csv", "w") as f:
    f.write("run_id,level,mirrored,h_lo_mm,h_hi_mm,n,t0_s,t1_s," + ",".join(k + "_mean," + k + "_std" for k in KEYS) + ",ls_over_q,cen_x_m,cen_y_m,gamma1,ls_bandfield,sdU_mm_s\n")
    for run in RUNS:
        q = QN[LEVEL[run]]/BP*1e4
        for lo, hi in BINS:
            rr = [r for r in F[run] if lo <= r["h"] < hi]
            if len(rr) < 2: continue
            U = np.nanmean([r["U"] for r in rr], 0); V = np.nanmean([r["V"] for r in rr], 0); b = dict(U=U, V=V, S=np.hypot(U, V)); BD[(run, lo)] = b
            st = {}
            for k in KEYS:
                v = np.array([r[k] for r in rr], float); v = v[np.isfinite(v)]; st[k] = (np.mean(v), np.std(v)) if len(v) else (np.nan, np.nan)
            lsb, _ = circ(U, V); g1, cx, cy = centre(U, V, np.sign(lsb) or 1)
            sd = np.sqrt(np.nanmean(np.nanvar([r["U"] for r in rr], 0) + np.nanvar([r["V"] for r in rr], 0)))*1e3
            f.write("%s,%s,%d,%d,%d,%d,%.0f,%.0f," % (run, LEVEL[run], MIR[run], lo, hi, len(rr), rr[0]["t"], rr[-1]["t"]) + ",".join("%.4g,%.4g" % st[k] for k in KEYS)
                    + ",%.4g,%.2f,%.2f,%.3f,%.4g,%.3g\n" % (st["ls"][0]/q, cx, cy, g1, lsb, sd))
    print("bands written", flush=True)

with open(OUT + "exp_corr.csv", "w") as f:
    f.write("level,h_lo_mm,h_hi_mm,run_a,run_b,speed_corr,vector_corr,rms_diff_over_rms_a,speed_ratio_b_over_a\n")
    for lv in ("low", "medium", "high"):
        rs = [r for r in RUNS if LEVEL[r] == lv]
        for lo, hi in BINS:
            for i, a in enumerate(rs):
                for b in rs[i+1:]:
                    if (a, lo) in BD and (b, lo) in BD: f.write("%s,%d,%d,%s,%s,%.3f,%.3f,%.3f,%.3f\n" % ((lv, lo, hi, a, b) + cmp(BD[(a, lo)], BD[(b, lo)])))
np.savez_compressed(OUT + "expall.npz", X=X, Y=Y, **{"mir_" + r: MIR[r] for r in RUNS}, **{"%s_%d_%s" % (r, lo, c): BD[(r, lo)][c] for (r, lo) in BD for c in ("U", "V")})
print("saved", OUT)
