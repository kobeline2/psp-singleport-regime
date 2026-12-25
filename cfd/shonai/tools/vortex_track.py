"""vortex_track.py -- 平均場 (既定 50 s 平均) の主渦と逆回りの渦の位置・大きさ・強さ, 噴流の着壁位置の時系列.

usage: python3 vortex_track.py <ケース> [<ケース> ...] [--tmin T] [--tmax T] [--block 50] [--out-dir DIR]
  surface_movie.py の読み込みと渦度 (vorticity) をそのまま使う. 計算はしない (表面データを読むだけ).

2026-12-01 修正 (版 2). 旧版は「反時計回り (渦度 > 0) の渦度が最大の領域」を主渦としていたため, 主渦が時計回りの
ケース (実寸の S51 型) では左上の隅の逆回りの小さな渦を追っていた. また壁から 0.2 m 以内を探さなかった.
旧版の出力 (~/surface_movies/vortex_track/*_track.csv) は消さずに残す. 版 2 の出力は別の場所・名前
(~/surface_movies/vortex_track_v2/*_track_v2.csv) にする.

版 2 の定義 (座標は CFD の図の向き: x 右, y 上. 反時計回りを +):
  流れ関数 psi: 平均場の渦度 w から  lap(psi) = -w,  解析領域 (実験 PIV の領域 Omega) の縁で psi = 0  を解く
    (DST-I による直接解法). 表面の流れは発散を持つので, psi は渦度 (回転成分) だけから作った流れ関数.
  主渦 = |psi| が最大の極値 (符号 s = sign(psi) = 回転の向き). 壁からの距離で除外しない.
  逆回りの渦 = 符号が -s の psi の極値のうち最大のもの.
  各渦の領域 = 極値を含み s psi > 0.5 s psi_ext の連結領域 (psi の半値の閉じた流線の内側).
    出力: 極値の位置 (中心), 領域の面積・重心, 循環 Gamma = 領域内の w の面積分 [m2/s] (= 半値の流線に沿った u.dl),
    psi_ext [m2/s], 中心から最も近い壁までの距離.
  噴流の着壁位置: 主渦が時計回り (s < 0) なら噴流は +y の壁, 反時計回りなら -y の壁へ曲がる. その壁から 0.10 m と
    0.20 m の行で, x 方向の流速 u (平滑) が負 (隅の逆回りの渦の戻り流れ) から正に変わる最初の x (0.2-2.6 m).
    戻り流れが無いときは NaN.
"""
import argparse, os, sys
import numpy as np
from scipy.fft import dstn, idstn
from scipy.ndimage import label, gaussian_filter, maximum_filter
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import surface_movie as sm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLS = ["t_mid_s", "main_sign", "main_x_m", "main_y_m", "main_cx_m", "main_cy_m", "main_area_m2", "main_gamma_m2_s",
        "main_psi_m2_s", "main_wall_m", "opp_x_m", "opp_y_m", "opp_area_m2", "opp_gamma_m2_s", "opp_psi_m2_s",
        "x_attach_010_m", "x_attach_020_m"]


def psi_from_vorticity(w, dx):
    """lap(psi) = -w on the grid, psi = 0 just outside the grid edges (DST-I, 5-point Laplacian)."""
    f = np.nan_to_num(w)
    ny, nx = f.shape
    lx = (2 * np.cos(np.pi * np.arange(1, nx + 1) / (nx + 1)) - 2) / dx ** 2
    ly = (2 * np.cos(np.pi * np.arange(1, ny + 1) / (ny + 1)) - 2) / dx ** 2
    return idstn(dstn(-f, type=1) / (ly[:, None] + lx[None, :]), type=1)


def region(psi, k, s):
    lab, _ = label(s * psi > 0.5 * s * psi[k], structure=np.ones((3, 3)))
    return lab == lab[k]


def extrema(psi, s, dx):
    """local extrema of s*psi (> 0), largest first."""
    sp = gaussian_filter(s * psi, 1.0)
    m = (sp == maximum_filter(sp, size=max(3, int(round(0.15 / dx)) | 1))) & (sp > 0)
    idx = np.argwhere(m)
    return sorted((tuple(i) for i in idx), key=lambda i: -s * psi[i])


def attach_x(X, Y, um, s, dist):
    yw = Y.max() + 0.5 * (Y[1, 0] - Y[0, 0]) if s < 0 else Y.min() - 0.5 * (Y[1, 0] - Y[0, 0])
    yrow = yw - dist if s < 0 else yw + dist
    j = int(np.argmin(np.abs(Y[:, 0] - yrow)))
    x = X[j]; u = gaussian_filter(np.nan_to_num(um[j]), 2.0)
    ok = (x >= 0.2) & (x <= 2.6)
    xs, us = x[ok], u[ok]
    neg = np.where(us < 0)[0]
    if len(neg) == 0:
        return np.nan
    for i in range(neg[0], len(us) - 1):
        if us[i] < 0 <= us[i + 1]:
            return xs[i] - us[i] * (xs[i + 1] - xs[i]) / (us[i + 1] - us[i])
    return np.nan


def track(path, tmin, tmax, block):
    ctx = sm.cfd_context(path)
    data = sm.load_cfd_frames(ctx, tmin, tmax)
    X, Y, U, V, t = data["X"], data["Y"], data["U"], data["V"], data["t"]
    dx = abs(X[0, 1] - X[0, 0])
    x0, x1 = X.min() - dx / 2, X.max() + dx / 2; y0, y1 = Y.min() - dx / 2, Y.max() + dx / 2
    rows, means = [], []
    for t0 in np.arange(t[0], t[-1] - block + 1e-6, block):
        sel = (t >= t0) & (t < t0 + block)
        um, vm = np.nanmean(U[..., sel], 2), np.nanmean(V[..., sel], 2)
        w = sm.vorticity(um, vm, dx)
        psi = psi_from_vorticity(w, dx)
        k = np.unravel_index(np.argmax(np.abs(psi)), psi.shape); s = float(np.sign(psi[k]))
        core = region(psi, k, s)
        wa = np.nan_to_num(w) * dx * dx
        main = [s, X[k], Y[k], X[core].mean(), Y[core].mean(), core.sum() * dx * dx, wa[core].sum(), psi[k],
                min(X[k] - x0, x1 - X[k], Y[k] - y0, y1 - Y[k])]
        ex = extrema(psi, -s, dx)
        if ex:
            ko = ex[0]; oc = region(psi, ko, -s)
            opp = [X[ko], Y[ko], oc.sum() * dx * dx, wa[oc].sum(), psi[ko]]
        else:
            oc = np.zeros_like(core); opp = [np.nan] * 5
        att = [attach_x(X, Y, um, s, d) for d in (0.10, 0.20)]
        rows.append([t0 + block / 2] + main + opp + att)
        means.append((t0, w, psi, core, oc))
    return np.array(rows, dtype=float), means, X, Y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="+")
    ap.add_argument("--tmin", type=float, default=300)
    ap.add_argument("--tmax", type=float, default=np.inf)
    ap.add_argument("--block", type=float, default=50)
    ap.add_argument("--out-dir", default=os.path.expanduser("~/surface_movies/vortex_track_v2"))
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    fig, ax = plt.subplots(5, 1, figsize=(8, 11), sharex=True)
    for path in a.cases:
        name = os.path.basename(path.rstrip("/"))
        r, means, X, Y = track(path, a.tmin, a.tmax, a.block)
        np.savetxt(os.path.join(a.out_dir, name + "_track_v2.csv"), r, delimiter=",", fmt="%.4f", header=",".join(COLS), comments="")
        for i, (col, lab) in enumerate([(2, "main centre x [m]"), (3, "main centre y [m]"), (7, "main circulation [m2/s]"),
                                        (15, "jet attach x (0.1 m from wall) [m]"), (10, "counter-rotating x [m]")]):
            ax[i].plot(r[:, 0], r[:, col], "o-", ms=3, label=name); ax[i].set_ylabel(lab, fontsize=8)
        print(name); print("  t_mid sign   x     y   (cx    cy)   area  Gamma    psi   wall |  opp x   y   area  Gamma | attach 0.1 0.2")
        for q in r:
            print("  %5.0f %+2.0f %5.2f %5.2f (%5.2f %5.2f) %5.2f %+6.3f %+7.4f %5.2f | %5.2f %5.2f %5.2f %+6.3f | %5.2f %5.2f"
                  % tuple(q[[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16]]))
        late = r[:, 0] >= r[0, 0]
        print("  range of main centre: x %.2f-%.2f, y %.2f-%.2f (std %.3f / %.3f m)" % (
            r[late, 2].min(), r[late, 2].max(), r[late, 3].min(), r[late, 3].max(), r[late, 2].std(), r[late, 3].std()))
        n = len(means); cols = min(n, 5); rws = (n + cols - 1) // cols
        f2, a2 = plt.subplots(rws, cols, figsize=(3.2 * cols, 2.2 * rws), squeeze=False)
        for ax2 in a2.ravel(): ax2.axis("off")
        for ax2, (t0, w, psi, core, oc) in zip(a2.ravel(), means):
            ax2.pcolormesh(X, Y, w, cmap="RdBu_r", vmin=-0.15, vmax=0.15, shading="auto")
            ax2.contour(X, Y, psi, 10, colors="0.3", linewidths=0.4)
            ax2.contour(X, Y, core.astype(float), [0.5], colors="k", linewidths=1.2)
            if oc.any():
                ax2.contour(X, Y, oc.astype(float), [0.5], colors="m", linewidths=1.0)
            ax2.set_aspect("equal"); ax2.set_title("%s %g-%g s" % (name, t0, t0 + a.block), fontsize=7); ax2.axis("on")
            ax2.set_xticks([]); ax2.set_yticks([])
        f2.tight_layout(); f2.savefig(os.path.join(a.out_dir, name + "_blocks_v2.png"), dpi=90)
    ax[0].legend(fontsize=7); ax[-1].set_xlabel("t [s]")
    fig.tight_layout(); fig.savefig(os.path.join(a.out_dir, "track_v2.png"), dpi=100)
    print("出力:", a.out_dir)


if __name__ == "__main__":
    main()
