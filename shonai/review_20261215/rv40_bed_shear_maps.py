# rv40_bed_shear_maps.py -- bed shear stress and near-bed flow direction of existing CFD snapshots
# (extracted read-only on the WS by ws_bed_shear_extract.py), compared between the two-gyre and the
# single-gyre stage. Fixed-bed CFD only: the maps show hydraulic conditions, not measured deposition.
# usage: python rv40_bed_shear_maps.py <folder with S*_*.npz> <out folder>
import sys, os, csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, ListedColormap, BoundaryNorm

src, out = sys.argv[1], sys.argv[2]
plt.rcParams['font.family'] = ['Yu Gothic', 'MS Gothic', 'sans-serif']
plt.rcParams['font.size'] = 9

RHO = 1000.0
LX, LY = 2.952, 1.962
XC, YC = LX / 2, LY / 2
DX = 0.03                      # map bin [m]
xe = np.arange(0, LX + 1e-9, DX); ye = np.arange(0, LY + 1e-9, LY / round(LY / DX))
xg = 0.5 * (xe[:-1] + xe[1:]); yg = 0.5 * (ye[:-1] + ye[1:])
X, Y = np.meshgrid(xg, yg)

# snapshots: (file, case, time, short description from the ledger cases.csv)
SNAP = [('S67_100', 'S67', 100, '形成前'),
        ('S67_300', 'S67', 300, '形成後'),
        ('S55_600', 'S55', 600, '維持'),
        ('S55_800', 'S55', 800, '維持')]
USTAR_EDGES = [0, 1, 2, 4, 1e9]                 # friction velocity classes [mm/s]


def binmean(x, y, v):
    ix = np.digitize(x, xe) - 1; iy = np.digitize(y, ye) - 1
    ok = (ix >= 0) & (ix < xg.size) & (iy >= 0) & (iy < yg.size)
    s = np.zeros((yg.size, xg.size)); n = np.zeros_like(s)
    np.add.at(s, (iy[ok], ix[ok]), v[ok]); np.add.at(n, (iy[ok], ix[ok]), 1)
    with np.errstate(invalid='ignore'):
        return s / n


def fill(a):
    b = a.copy(); b[~np.isfinite(b)] = 0.0
    return b


rows = []
fig, axs = plt.subplots(3, 4, figsize=(15, 8.6), constrained_layout=True)
cmap_cls = ListedColormap(['#4b6cb0', '#a9c4e8', '#f4d58d', '#d1603d'])
for k, (f, case, t, desc) in enumerate(SNAP):
    d = np.load(os.path.join(src, f + '.npz'))
    x, y, tau, s = d['x'], d['y'], d['tau'], d['surf']
    h = float(np.median(s[s[:, 0] > 0.3, 2]))
    us = binmean(s[:, 0], s[:, 1], s[:, 3]); vs = binmean(s[:, 0], s[:, 1], s[:, 4])
    # near-bed flow direction is opposite to the stored wallShearStress (checked on the jet axis)
    tx = binmean(x, y, -tau[:, 0]) * RHO; ty = binmean(x, y, -tau[:, 1]) * RHO
    tm = binmean(x, y, np.linalg.norm(tau[:, :2], axis=1)) * RHO          # [Pa]
    sp = np.hypot(us, vs)
    ustar = np.sqrt(tm / RHO) * 1000                                      # [mm/s]

    # surface angular momentum per unit area G (+ = counter-clockwise in CFD axes) and state index SI
    rx, ry = X - XC, Y - YC
    lz = rx * vs - ry * us
    G = np.nanmean(lz); SI = G / np.nanmean(np.hypot(rx, ry) * sp)
    # effective friction coefficient linking surface speed and bed shear
    okc = np.isfinite(tm) & (sp > 0.005)
    cf = np.nanmedian(tm[okc] / (RHO * sp[okc] ** 2))
    # turning of the near-bed flow relative to the surface flow (+ = to the left of the surface flow)
    ang = np.degrees(np.arctan2(us * ty - vs * tx, us * tx + vs * ty))
    far = okc & (X > 0.6)
    frac = [float(np.nanmean((ustar[np.isfinite(ustar)] >= a))) for a in USTAR_EDGES[1:4]]
    rows.append([case, t, desc, round(h * 1000, 1), round(G * 1e4, 1), round(SI, 2),
                 round(np.nanmean(tm) * 1000, 2), round(np.nanmedian(tm) * 1000, 2),
                 round(np.nanpercentile(tm, 99) * 1000, 1), round(np.nanmax(tm) * 1000, 1),
                 round(np.nanmedian(ustar), 2), *[round(v, 3) for v in frac], round(cf, 4),
                 round(float(np.nanmedian(ang[far])), 1), round(float(np.nanmedian(np.abs(ang[far]))), 1)])

    ttl = f'{case} t = {t} s（h = {h*1000:.0f} mm，SI = {SI:+.2f}）'
    ax = axs[0, k]
    pc0 = ax.pcolormesh(xe, ye, sp * 100, cmap='viridis', vmin=0, vmax=8, shading='flat')
    ax.streamplot(xg, yg, fill(us), fill(vs), color='w', density=1.1, linewidth=0.6, arrowsize=0.6)
    ax.set_title(ttl + '\n水面の流速 [cm/s]')
    ax = axs[1, k]
    pc1 = ax.pcolormesh(xe, ye, tm * 1000, cmap='magma', norm=LogNorm(0.5, 150), shading='flat')
    ax.streamplot(xg, yg, fill(tx), fill(ty), color='w', density=1.1, linewidth=0.6, arrowsize=0.6)
    ax.set_title('底面せん断応力 [mPa] と底面近くの流れの向き')
    ax = axs[2, k]
    pc2 = ax.pcolormesh(xe, ye, ustar, cmap=cmap_cls, norm=BoundaryNorm([0, 1, 2, 4, 100], 4), shading='flat')
    ax.set_title('摩擦速度 u* の区分 [mm/s]')
    for a in axs[:, k]:
        a.set_aspect('equal'); a.set_xlim(0, LX); a.set_ylim(0, LY)
        a.set_xlabel('x [m]'); a.set_ylabel('y [m]')
        a.plot([0, 0], [YC - 0.055, YC + 0.055], color='r', lw=3)
fig.colorbar(pc0, ax=axs[0, :], shrink=0.8, label='cm/s')
fig.colorbar(pc1, ax=axs[1, :], shrink=0.8, label='mPa')
cb = fig.colorbar(pc2, ax=axs[2, :], shrink=0.8, ticks=[0.5, 1.5, 3, 6])
cb.ax.set_yticklabels(['< 1', '1–2', '2–4', '> 4'])
fig.suptitle('既存の計算（固定床，medium 0.5 L/s，k-ω SST，全壁 Spalding）の底面の水理条件．堆砂の実測・予測ではない', fontsize=11)
fig.savefig(os.path.join(out, 'fig_cfd_bed_shear.png'), dpi=160)

with open(os.path.join(out, 'cfd_bed_shear_summary.csv'), 'w', newline='', encoding='utf-8-sig') as fo:
    w = csv.writer(fo)
    w.writerow(['case', 't_s', 'state', 'h_mm', 'G_cm2_s', 'SI', 'tau_mean_mPa', 'tau_median_mPa', 'tau_p99_mPa',
                'tau_max_mPa', 'ustar_median_mm_s', 'area_ustar_ge1', 'area_ustar_ge2', 'area_ustar_ge4',
                'cf_eff_median', 'turn_median_deg', 'abs_turn_median_deg'])
    w.writerows(rows)
for r in rows:
    print(r)
