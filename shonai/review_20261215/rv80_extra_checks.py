# rv80_extra_checks.py -- extra checks for the discussion draft (2026-12-21).
# Reads existing tables only: out/gyre_blocks.csv, out/gyre_runs.csv,
# H:/local/derived/metrics/band_metrics.csv (read-only). Writes out/extra_checks_20261221.csv.
#   python -X utf8 rv80_extra_checks.py [path to band_metrics.csv]
import csv
import math
import sys
from collections import defaultdict

A_BASIN = 2.952 * 1.962      # m2, measured inner plan area
L_X, L_Y = 2.952, 1.962      # m
B_PORT, A_PORT = 0.11, 0.055  # m, port width and height
Q = {'low': 0.25e-3, 'medium': 0.5e-3, 'high': 0.75e-3}  # m3/s, nominal
CF = 0.009                    # bed friction coefficient assumed from the medium CFD (S55, S67)


def read(path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def fl(x):
    try:
        return float(x)
    except ValueError:
        return float('nan')


def first_stretch(flags, t, h, min_s=60.0):
    """First block that starts a run of True lasting at least min_s (same rule as rv20)."""
    i = 0
    while i < len(flags):
        if flags[i]:
            j = i
            while j + 1 < len(flags) and flags[j + 1]:
                j += 1
            if t[j] - t[i] + 10.0 >= min_s:
                return t[i], h[i]
            i = j + 1
        else:
            i += 1
    return float('nan'), float('nan')


def mean(v):
    v = [x for x in v if not math.isnan(x)]
    return sum(v) / len(v) if v else float('nan')


blocks = defaultdict(list)
for r in read('out/gyre_blocks.csv'):
    blocks[r['run_id']].append(r)
runs = {r['run_id']: r for r in read('out/gyre_runs.csv')}
out = []

print('== A. rotation at the start of recording vs final rotation')
for rid, r in runs.items():
    s0, sd = fl(r['SI_start']), fl(r['SI_deep'])
    same = (s0 > 0) == (sd > 0)
    print(f"{rid} {r['level']:6s} SI_start {s0:+.2f}  SI_deep {sd:+.2f}  same sign {same}  h_form {fl(r['h_form_SI06_mm']):.0f}")
    out.append(dict(check='A_start_vs_final', run_id=rid, level=r['level'], key='SI_start', value=s0))
    out.append(dict(check='A_start_vs_final', run_id=rid, level=r['level'], key='same_sign', value=int(same)))

print('== B. sensitivity of the formation depth to the SI threshold (|G| >= 1.33 q, >= 60 s)')
for rid, bl in blocks.items():
    lev = bl[0]['level']
    t = [fl(b['t_s']) for b in bl]
    h = [fl(b['h_mm']) for b in bl]
    si = [abs(fl(b['SI'])) for b in bl]
    gq = [abs(fl(b['G_over_q'])) for b in bl]
    row = []
    for thr in (0.5, 0.6, 0.7):
        tf, hf = first_stretch([g >= 1.33 and s >= thr for g, s in zip(gq, si)], t, h)
        row.append(hf)
        out.append(dict(check='B_threshold', run_id=rid, level=lev, key=f'h_form_SI{thr}', value=hf))
    print(f"{rid} {lev:6s} h_form [mm] SI>=0.5/0.6/0.7: " + ' / '.join(f'{x:5.1f}' for x in row))

print('== C. after formation: time for |G|/q to reach 90 % of the deep mean; trend for h >= 75 mm')
for rid, bl in blocks.items():
    r = runs[rid]
    lev = r['level']
    tf = fl(r['t_form_SI06_s'])
    gdeep = abs(fl(r['Gq_deep']))
    t = [fl(b['t_s']) for b in bl]
    h = [fl(b['h_mm']) for b in bl]
    gq = [abs(fl(b['G_over_q'])) for b in bl]
    ur = [fl(b['Urms_m_s']) for b in bl]
    # linear trend of |G|/q and Urms against depth for h >= 75 mm (per cent of the mean per cm)
    idx = [i for i in range(len(h)) if h[i] >= 75]
    hm = mean([h[i] for i in idx])

    def slope(v):
        vm = mean([v[i] for i in idx])
        num = sum((h[i] - hm) * (v[i] - vm) for i in idx)
        den = sum((h[i] - hm) ** 2 for i in idx)
        return num / den * 10 / vm * 100

    t90 = float('nan')
    if not math.isnan(tf):
        for i in range(len(t)):
            if t[i] >= tf and gq[i] >= 0.9 * gdeep:
                t90 = t[i] - tf
                break
    print(f"{rid} {lev:6s} t90-t_form {t90:6.0f} s   d|G|/q {slope(gq):+5.1f} %/cm   dUrms {slope(ur):+5.1f} %/cm (h>=75)")
    out.append(dict(check='C_trend_deep', run_id=rid, level=lev, key='Gq_pct_per_cm', value=slope(gq)))
    out.append(dict(check='C_trend_deep', run_id=rid, level=lev, key='Urms_pct_per_cm', value=slope(ur)))

print('== D. jet at x = 1.0 m for h >= 75 mm: centre speed / port speed, half width')
for rid, bl in blocks.items():
    lev = bl[0]['level']
    up = Q[lev] / (B_PORT * A_PORT)
    deep = [b for b in bl if fl(b['h_mm']) >= 75]
    uc = mean([fl(b['Uc_x10_m_s']) for b in deep])
    bh = mean([fl(b['bhalf_x10_m']) for b in deep])
    print(f"{rid} {lev:6s} Uc/Up {uc / up:.2f}  Uc {uc * 100:.1f} cm/s  half width {bh * 100:.1f} cm")
    out.append(dict(check='D_jet_x10', run_id=rid, level=lev, key='Uc_over_Up', value=uc / up))
    out.append(dict(check='D_jet_x10', run_id=rid, level=lev, key='bhalf_m', value=bh))

print('== F. filling rate against bed friction: (Q/A) / (cf * Urms), h >= 75 mm')
for rid, r in runs.items():
    lev = r['level']
    ratio = (Q[lev] / A_BASIN) / (CF * fl(r['Urms_deep']))
    print(f"{rid} {lev:6s} Urms {fl(r['Urms_deep']) * 100:.2f} cm/s  ratio {ratio:.2f}")
    out.append(dict(check='F_fill_over_friction', run_id=rid, level=lev, key='ratio', value=ratio))

print('== E. outflow: measured mean surface speed vs semicircular sink Q/(pi r h)')
# area mean of 1/r over the basin, port centred on the x = 0 wall
n = 400
acc = 0.0
for i in range(n):
    x = (i + 0.5) * L_X / n
    for j in range(n):
        y = (j + 0.5) * L_Y / n - L_Y / 2
        acc += 1.0 / math.hypot(x, y)
inv_r_mean = acc / n / n
print(f'area mean of 1/r = {inv_r_mean:.3f} 1/m')
# Continuity with a uniformly falling surface: the flux through the arc at distance r is Q * (area outside r) / A,
# so the area mean of the inward radial depth-averaged speed is exactly Q * <r> / (A h). mean|V| cannot be smaller.
acc = 0.0
for i in range(n):
    x = (i + 0.5) * L_X / n
    for j in range(n):
        y = (j + 0.5) * L_Y / n - L_Y / 2
        acc += math.hypot(x, y)
r_mean = acc / n / n
print(f'mean distance from the port <r> = {r_mean:.3f} m')
band_path = sys.argv[1] if len(sys.argv) > 1 else 'H:/local/derived/metrics/band_metrics.csv'
for r in read(band_path):
    if r['mode'] != 'outflow':
        continue
    lev, h = r['flow_level'], fl(r['depth_m_mean'])
    pred = Q[lev] / (math.pi * h) * inv_r_mean
    cont = Q[lev] * r_mean / (A_BASIN * h)
    meas = fl(r['mean_speed_mean'])
    out.append(dict(check='E_outflow_continuity', run_id=r['run_id'], level=lev, key=f"measured_over_continuity_{r['band_id']}", value=meas / cont))
    out.append(dict(check='E_outflow_continuity', run_id=r['run_id'], level=lev, key=f"continuity_mm_s_{r['band_id']}", value=cont * 1000))
    print(f"{r['run_id']} {lev:6s} {r['band_id']} h {h * 100:4.1f} cm  measured {meas * 1000:5.2f} mm/s  sink {pred * 1000:5.2f} mm/s"
          f"  ratio {meas / pred:4.2f}  resolved {r['E_resolved']}  valid {fl(r['valid_fraction_mean']):.2f}")
    out.append(dict(check='E_outflow_sink', run_id=r['run_id'], level=lev, key=f"ratio_{r['band_id']}", value=meas / pred))

with open('out/extra_checks_20261221.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['check', 'run_id', 'level', 'key', 'value'])
    w.writeheader()
    w.writerows(out)
print('wrote out/extra_checks_20261221.csv', len(out))
