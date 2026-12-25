#!/usr/bin/env python3
"""basin_mesh.py -- mesh generator for the single-port basin (cfd/shonai). Makes a mesh only, runs no flow solver.

    basin_mesh.py OUTDIR [shape.json] [mesh.json] [key=value ...]

The SHAPE (what the basin looks like) and the MESH settings (how fine it is) are two independent dictionaries, so
one mesh setting can be used for every shape and the other way round. Missing keys keep the defaults below.
key=value changes one key of either dictionary, for example  R=0.5  base=0.0102.

Method: a plan-view mesh of quadrilaterals (Gmsh) is extruded with ONE list of z layers. The cells stay in vertical
columns, so the bed layer is the same everywhere. All sizes are lengths [m], never cell counts.
Needs: gmsh 4 on PATH, numpy. Units: m, degrees.
"""
import json, math, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np

SHAPE = dict(
    L=2.952, W=1.962, H=0.13,   # basin length (x), width (y), height of the domain (z)
    R=0.0,                      # radius of the four rounded corners (0 = square corners)
    port_y=None,                # y of the port centre on the wall x = 0 (None = middle of the wall)
    port_b=0.11, port_h=0.055,  # port width and height (sill at the bed)
    groynes=[],                 # list of dicts: x [m] at the wall, side "N" (y = W) or "S" (y = 0), length, width,
)                               #   height (0 = emergent), angle [deg] from the wall normal, + = tip towards +x

MESH = dict(
    base=0.0145, port=0.007, wall=0.009, tip=0.005, # plan sizes: background, port, side wall, groyne
    corner=0.0042, corner_d=0.05, # square corners of the basin (their thin cells have the fewest neighbours)
    port_d1=0.10, port_d2=1.00,   # port size up to the distance d1 from the port, growing to base at d2
    wall_d=0.10, tip_d1=0.02, tip_d2=0.30,          # the same for side walls and groynes
    relax=100,                    # steps of the size equalisation of the plan mesh (0 = off)
    relax_angle=50,               #   and the largest angle deviation [deg] it may cause
    split=0,                      # 1 = cut every plan cell into 2 x 2 (exactly nested finer mesh)
    h1=0.0005, rz=1.20,           # first bed layer and growth ratio of the layers
    hs=0.0035, zs=0.055,          # largest layer below zs (range of the water surface)
    hair=0.012,                   # largest layer in the air above zs
    htop=0.001,                   # first layer above the top of a submerged groyne
    algo=11,                      # Gmsh 2-D algorithm (11 = quasi-structured quads, 6 = frontal, more irregular)
    tries=[1, 1.02, 1.035, 1.05, 0.98, 0.96],  # algorithm 11 reacts abruptly to small changes of the sizes: `base` is
                                  #   multiplied by these factors and the best plan mesh is kept
    plan="",                      # an existing plan*.msh to use instead of running Gmsh (same plan, other layers or split;
                                  #   Gmsh does not give exactly the same mesh twice, so keep the .msh of meshes in use)
    timeout=900, nproc=16,        # seconds allowed for one Gmsh run; number of processors of the split
)


# ------------------------------------------------------------------ vertical layers
def graded(z0, z1, size):
    """edges from z0 to z1 whose local spacing follows size(z)"""
    s = np.linspace(z0, z1, 20001); f = 1 / size(s)
    I = np.concatenate([[0], np.cumsum(.5 * (f[1:] + f[:-1]) * np.diff(s))]); n = max(1, math.ceil(I[-1] - 0.35))
    return np.interp(np.arange(n + 1) * I[-1] / n, I, s)


def z_edges(shape, m):
    """bed layer, surface range, air; edges fall exactly on the port top and on every submerged groyne top"""
    g = math.log(m["rz"]); tops = sorted({q["height"] for q in shape["groynes"] if q["height"] > 0})
    a0 = m["h1"] * g / (m["rz"] - 1)                       # makes the first layer equal to h1
    def size(z):
        s = np.minimum(a0 + g * z, m["hs"])
        for t in tops: s = np.minimum(s, np.where(z >= t, m["htop"] * g / (m["rz"] - 1) + g * (z - t), m["htop"] + g * (t - z)))
        return np.where(z > m["zs"], np.minimum(m["hs"] + g * (z - m["zs"]), m["hair"]), s)
    cuts = sorted({0.0, shape["port_h"], shape["H"], *tops}); e = [0.0]
    for a, b in zip(cuts[:-1], cuts[1:]): e += list(graded(a, b, size)[1:]); e[-1] = b
    return np.array(e)


# ------------------------------------------------------------------ plan geometry
def groyne_polygon(g, W, over=0.0):
    """four corners of a groyne; `over` extends it through the wall (needed when it is inclined)"""
    s = -1 if g["side"] == "N" else 1; a = math.radians(g.get("angle", 0)); root = np.array([g["x"], W if s < 0 else 0.0])
    d = np.array([math.sin(a), s * math.cos(a)]); n = np.array([d[1], -d[0]]) * g["width"] / 2
    p = [root - over * d + n, root - over * d - n, root + g["length"] * d - n, root + g["length"] * d + n]
    return np.array(p)


def inside(poly, X):
    e = np.roll(poly, -1, 0) - poly; v = X[:, None] - poly[None]; c = e[None, :, 0] * v[..., 1] - e[None, :, 1] * v[..., 0]
    return (c > 0).all(1) | (c < 0).all(1)


def seg_dist(X, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float); t = np.clip(((X - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(X - a - t[:, None] * (b - a), axis=1)


def wall_dist(X, L, W, R):
    c = np.array([L / 2, W / 2]); q = np.abs(X - c) - (c - R)   # rounded rectangle
    return -(np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - R)


def target_size(X, S, m):
    """requested plan size at the points X"""
    ramp = lambda lo, d, d1, d2: lo + (m["base"] - lo) * np.clip((d - d1) / (d2 - d1), 0, 1)
    yp, b = S["port_y"], S["port_b"]; s = ramp(m["port"], seg_dist(X, (0, yp - b / 2), (0, yp + b / 2)), m["port_d1"], m["port_d2"])
    s = np.minimum(s, ramp(m["wall"], wall_dist(X, S["L"], S["W"], S["R"]), 0, m["wall_d"]))
    if S["R"] == 0: s = np.minimum(s, ramp(m["corner"], np.min([np.hypot(X[:, 0] - x, X[:, 1] - y) for x in (0, S["L"]) for y in (0, S["W"])], 0), 0, m["corner_d"]))
    for g in S["groynes"]:
        p = groyne_polygon(g, S["W"]); d = np.min([seg_dist(X, p[i], p[(i + 1) % 4]) for i in range(4)], 0); s = np.minimum(s, ramp(m["tip"], d, m["tip_d1"], m["tip_d2"]))
    return s


def is_symmetric(S):
    if abs(S["port_y"] - S["W"] / 2) > 1e-9: return False
    key = lambda g, side: (g["x"], side, g["length"], g["width"], g["height"], g.get("angle", 0)); flip = dict(N="S", S="N")
    return sorted(key(g, g["side"]) for g in S["groynes"]) == sorted(key(g, flip[g["side"]]) for g in S["groynes"])


def write_geo(path, S, m, half, algo):
    L, W, R, yp, b = S["L"], S["W"], S["R"], S["port_y"], S["port_b"]; o = ['SetFactory("OpenCASCADE");']; cnt = [0, 0]
    def pt(x, y): cnt[0] += 1; o.append("Point(%d) = {%.10g,%.10g,0};" % (cnt[0], x, y)); return cnt[0]
    def edge(a, c, centre=None):
        mid = None if centre is None else pt(*centre); cnt[1] += 1
        o.append("Line(%d) = {%d,%d};" % (cnt[1], a, c) if mid is None else "Circle(%d) = {%d,%d,%d};" % (cnt[1], a, mid, c)); return c
    if half: first = pt(0, yp); e = edge(first, pt(L, yp))
    else:
        first = pt(R, 0); e = edge(first, pt(L - R, 0))
        if R > 0: e = edge(e, pt(L, R), (L - R, R))
    e = edge(e, pt(L, W - R))
    if R > 0: e = edge(e, pt(L - R, W), (L - R, W - R))
    e = edge(e, pt(R, W))
    if R > 0: e = edge(e, pt(0, W - R), (R, W - R))
    e = edge(e, pt(0, yp + b / 2))
    if half: edge(e, first)
    else:
        e = edge(e, pt(0, yp - b / 2))
        if R > 0: e = edge(e, pt(0, R)); edge(e, first, (R, R))
        else: edge(e, first)
    nc = cnt[1]; o.append("Curve Loop(1) = {1:%d}; Plane Surface(1) = {1};" % nc)
    G = [g for g in S["groynes"] if not half or g["side"] == "N"]
    for i, g in enumerate(G):
        q = [pt(*c) for c in groyne_polygon(g, W, over=g["width"] + 0.02)]
        for j in range(4): edge(q[j], q[(j + 1) % 4])
        o.append("Curve Loop(%d) = {%d:%d}; Plane Surface(%d) = {%d}; BooleanIntersection(%d) = { Surface{%d}; Delete; }{ Surface{1}; };" % (10 + i, cnt[1] - 3, cnt[1], 10 + i, 10 + i, 50 + i, 10 + i))
    if G: o.append("BooleanFragments{ Surface{1}; Delete; }{ Surface{50:%d}; Delete; }" % (49 + len(G)))
    # size = the same formulas as target_size(), through Gmsh distance fields
    t = 1e-5; y0 = yp if half else yp - b / 2; gc = []
    o.append("pc() = Curve In BoundingBox{%g,%.10g,-1,%g,%.10g,1};" % (-t, y0 - t, t, yp + b / 2 + t))
    o.append("wc() = Abs(CombinedBoundary{ Surface{:}; }); wc() -= pc();" + (" sy() = Curve In BoundingBox{%g,%.10g,-1,%.10g,%.10g,1}; wc() -= sy();" % (-t, yp - t, L + t, yp + t) if half else ""))
    for i, g in enumerate(G):
        p = groyne_polygon(g, W, over=g["width"]); p[:, 1] = np.clip(p[:, 1], 0, W); a, c = p.min(0) - t, p.max(0) + t
        o.append("g%d() = Abs(Boundary{ Surface{ Surface In BoundingBox{%.10g,%.10g,-1,%.10g,%.10g,1} }; }); g%d() -= wc();" % (i, *a, *c, i)); gc.append("g%d()" % i)
    f = []
    for curves, lo, d1, d2 in [("pc()", m["port"], m["port_d1"], m["port_d2"]), ("wc()", m["wall"], 0, m["wall_d"])] + [(",".join(gc), m["tip"], m["tip_d1"], m["tip_d2"])] * bool(G):
        k = 2 * len(f) + 1; f.append(k + 1)
        o.append("Field[%d] = Distance; Field[%d].CurvesList = {%s}; Field[%d].Sampling = 1000;" % (k, k, curves, k))
        o.append("Field[{0}] = Threshold; Field[{0}].InField = {1}; Field[{0}].SizeMin = {2:g}; Field[{0}].SizeMax = {3:g}; Field[{0}].DistMin = {4:g}; Field[{0}].DistMax = {5:g};".format(k + 1, k, lo, m["base"], d1, d2))
    if R == 0:
        k = 2 * len(f) + 1; f.append(k + 1); pts = [(x, y) for x in (0, L) for y in ((W,) if half else (0, W))]
        o += ["q%d() = Point In BoundingBox{%.10g,%.10g,-1,%.10g,%.10g,1};" % (i, x - t, y - t, x + t, y + t) for i, (x, y) in enumerate(pts)]
        o.append("Field[%d] = Distance; Field[%d].PointsList = {%s};" % (k, k, ",".join("q%d()" % i for i in range(len(pts)))))
        o.append("Field[{0}] = Threshold; Field[{0}].InField = {1}; Field[{0}].SizeMin = {2:g}; Field[{0}].SizeMax = {3:g}; Field[{0}].DistMin = 0; Field[{0}].DistMax = {4:g};".format(k + 1, k, m["corner"], m["base"], m["corner_d"]))
    o.append("Field[99] = Min; Field[99].FieldsList = {%s}; Background Field = 99;" % ",".join(map(str, f)))
    o.append("Mesh.MeshSizeExtendFromBoundary = 0; Mesh.MeshSizeFromPoints = 0; Mesh.MeshSizeFromCurvature = 0;")
    o.append("Mesh.Algorithm = %d; Mesh.RecombinationAlgorithm = %d; Mesh.RecombineAll = 1; Mesh.Smoothing = 20; Mesh.MshFileVersion = 2.2;" % (algo, 1 if algo == 11 else 2))
    open(path, "w").write("\n".join(o) + "\n")


def read_msh(path):
    T = open(path).read().split("\n"); i = T.index("$Nodes"); k = int(T[i + 1]); N = np.array([l.split() for l in T[i + 2:i + 2 + k]], float)
    idx = np.full(int(N[:, 0].max()) + 1, -1); idx[N[:, 0].astype(int)] = np.arange(k); i = T.index("$Elements"); Q = []
    for l in T[i + 2:i + 2 + int(T[i + 1])]:
        a = l.split()
        if a[1] == "2": raise ValueError("triangles in the plan mesh")
        if a[1] == "3": Q.append([int(v) for v in a[-4:]])
    Q = idx[np.array(Q)]; use = np.unique(Q); re_ = np.full(k, -1); re_[use] = np.arange(len(use)); return N[use, 1:3], re_[Q]


def area(X, Q): P = X[Q]; d1, d2 = P[:, 2] - P[:, 0], P[:, 3] - P[:, 1]; return .5 * (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])


def corner_dev(X, Q):
    """largest deviation of the corner angles of each cell from 90 deg"""
    P = X[Q]; a = np.roll(P, -1, 1) - P; b = np.roll(P, 1, 1) - P; c = (a * b).sum(2) / np.linalg.norm(a, axis=2) / np.linalg.norm(b, axis=2)
    return np.abs(np.degrees(np.arccos(np.clip(c, -1, 1))) - 90).max(1)


def plan_mesh(out, S, m, half):
    """try several slightly different sizes side by side and keep the best plan mesh (always judged by the requested sizes)"""
    if m["plan"]: X, Q = read_msh(m["plan"]); A = area(X, Q); return X, np.where(A[:, None] < 0, Q[:, ::-1], Q)
    def run(a):
        k, fac = a; n = "%s/plan%d" % (out, k); write_geo(n + ".geo", S, dict(m, base=m["base"] * fac), half, int(m["algo"]))
        if os.path.exists(n + ".msh"): os.remove(n + ".msh")
        try: subprocess.run(["gmsh", "-2", n + ".geo", "-o", n + ".msh"], stdout=open(n + ".log", "w"), stderr=subprocess.STDOUT, timeout=m["timeout"]); X, Q = read_msh(n + ".msh")
        except (subprocess.TimeoutExpired, OSError, ValueError) as e: return None, "  try %d (base x %.3f): no mesh (%s)" % (k, fac, type(e).__name__)
        A = area(X, Q); Q = np.where(A[:, None] < 0, Q[:, ::-1], Q); A = np.abs(A); t = target_size(X[Q].mean(1), S, m); r = np.sqrt(A) / t; dev = corner_dev(X, Q)
        # too many cells, large angles and cells larger than requested count against a plan mesh (a good one scores 1.5-2)
        score = len(Q) / (A / t ** 2).sum() + np.quantile(dev, .95) / 30 + 5 * max(0, np.quantile(r, .99) - 1.05)
        return (score, k, X, Q), "  try %d (base x %.3f): %d cells, size / requested size 1 %% %.2f, median %.2f, 99 %% %.2f; angle deviation mean %.1f, max %.1f deg; score %.2f" % (k, fac, len(Q), *np.quantile(r, [.01, .5, .99]), dev.mean(), dev.max(), score)
    with ThreadPoolExecutor(len(m["tries"])) as ex: res = list(ex.map(run, enumerate(m["tries"])))
    print("\n".join(t for _, t in res)); ok = [b for b, _ in res if b]
    if not ok: sys.exit("no plan mesh, see %s/plan*.log" % out)
    best = min(ok, key=lambda b: b[0]); shutil.copy("%s/plan%d.msh" % (out, best[1]), out + "/used.msh"); print("  used: try %d (kept as %s/used.msh)" % (best[1], out)); return best[2], best[3]


def equalise(X, Q, S, m):
    """move inner nodes towards the cells that are larger than requested (boundary nodes stay); the step with the
    smallest oversize is kept, as long as the corner angles do not get clearly worse"""
    E = np.sort(np.stack([Q, np.roll(Q, -1, 1)], 2).reshape(-1, 2), 1); U, c = np.unique(E, axis=0, return_counts=True); free = np.ones(len(X), bool); free[np.unique(U[c == 1])] = False
    X = X.copy(); dev = corner_dev(X, Q); dev0, dmax = np.quantile(dev, .99), dev.max(); best = None
    for g in S["groynes"]: free &= np.min([seg_dist(X, p, q) for P in [groyne_polygon(g, S["W"])] for p, q in zip(P, np.roll(P, -1, 0))], 0) > 1e-6
    for it in range(m["relax"] + 1):
        c = X[Q].mean(1); A = area(X, Q); r = A / target_size(c, S, m) ** 2; d = corner_dev(X, Q)
        if A.min() > 0 and (it == 0 or (np.quantile(d, .99) < dev0 + 5 and d.max() < max(dmax + 5, m["relax_angle"]))) and (best is None or r.max() < best[0] - 1e-4): best = (r.max(), X.copy(), it, d.max())
        w = np.repeat(r ** 2, 4); q = Q.ravel(); sw = np.bincount(q, w, len(X)); N = np.stack([np.bincount(q, w * np.repeat(c[:, j], 4), len(X)) / np.maximum(sw, 1e-30) for j in (0, 1)], 1); X[free] += .5 * (N - X)[free]
    print("  size equalisation: step %d of %d, largest cell %.2f times the requested size, largest angle deviation %.1f deg" % (best[2], m["relax"], math.sqrt(best[0]), best[3])); return best[1]


def mirror(X, Q, yp):
    on = np.abs(X[:, 1] - yp) < 1e-7; X = X.copy(); X[on, 1] = yp; k = np.arange(len(X)); k[~on] = len(X) + np.arange((~on).sum()); Y = X[~on].copy(); Y[:, 1] = 2 * yp - Y[:, 1]
    return np.vstack([X, Y]), np.vstack([Q, k[Q][:, ::-1]])


def split4(X, Q, S):
    """2 x 2 cells out of every cell; new nodes on a rounded corner are moved onto the arc"""
    E = np.sort(np.stack([Q, np.roll(Q, -1, 1)], 2).reshape(-1, 2), 1); U, inv, c = np.unique(E, axis=0, return_inverse=True, return_counts=True); inv = inv.reshape(-1, 4); M = X[U].mean(1); R = S["R"]
    if R > 0:
        for cx in (R, S["L"] - R):
            for cy in (R, S["W"] - R):
                s = (c == 1) & ((M[:, 0] - cx) * (1 if cx > S["L"] / 2 else -1) > 0) & ((M[:, 1] - cy) * (1 if cy > S["W"] / 2 else -1) > 0) & (wall_dist(M, S["L"], S["W"], R) < 1e-3)
                v = M[s] - (cx, cy); M[s] = (cx, cy) + v * (R / np.linalg.norm(v, axis=1))[:, None]
    n, k = len(X), len(M); mid = np.arange(len(Q)) + n + k; q = [np.stack([Q[:, j], n + inv[:, j], mid, n + inv[:, j - 1]], 1) for j in range(4)]
    return np.vstack([X, M, X[Q].mean(1)]), np.vstack(q)


# ------------------------------------------------------------------ extrusion and OpenFOAM files
def head(cls, obj, fmt="ascii"): return 'FoamFile\n{ version 2.0; format %s; arch "LSB;label=32;scalar=64"; class %s; object %s; }\n' % (fmt, cls, obj)


def wlist(path, cls, arrays):
    with open(path, "wb") as f:
        f.write(head(cls, os.path.basename(path), "binary").encode())
        for a in arrays: f.write(("%d\n(" % len(a)).encode()); f.write(a.tobytes()); f.write(b")\n")


def split_columns(c, w, n):
    """recursive halving of the plan cells in the longer direction, weighted with the cells of each column"""
    p = np.zeros(len(c), int)
    def rec(i, a, k):
        if k == 1: p[i] = a; return
        o = i[np.argsort(c[i, np.argmax(np.ptp(c[i], 0))], kind="stable")]; s = np.cumsum(w[o]); j = np.searchsorted(s, s[-1] * (k // 2) / k); rec(o[:j], a, k // 2); rec(o[j:], a + k // 2, k - k // 2)
    rec(np.arange(len(c)), 0, n); return p


def extrude(out, S, m, X, Q, ze):
    nz, nP = len(ze) - 1, len(X); c = X[Q].mean(1); o = np.lexsort((c[:, 1], np.round(c[:, 0] / .03))); Q, c = Q[o], c[o]
    lo = np.zeros(len(Q), int)                                   # first fluid layer of each column
    for g in S["groynes"]:
        s = inside(groyne_polygon(g, S["W"], over=g["width"] + .02), c); lo[s] = np.maximum(lo[s], nz if g["height"] <= 0 else int(np.argmin(abs(ze - g["height"]))))
    act = np.arange(nz)[None] >= lo[:, None]; cid = np.full(act.shape, -1); cid[act] = np.arange(act.sum())
    # plan edges: c0 is the cell that has the edge in its own direction
    E = np.stack([Q, np.roll(Q, -1, 1)], 2).reshape(-1, 2); ec = np.repeat(np.arange(len(Q)), 4); _, first, inv, cnt = np.unique(np.sort(E, 1), axis=0, return_index=True, return_inverse=True, return_counts=True); inv = inv.ravel(); sec = np.full(len(first), -1); k = np.arange(len(E)) != first[inv]; sec[inv[k]] = ec[k]
    a, d, c0, c1 = E[first, 0], E[first, 1], ec[first], sec; mid = X[E[first]].mean(1); port = (c1 < 0) & (mid[:, 0] < 1e-6) & (abs(mid[:, 1] - S["port_y"]) < S["port_b"] / 2)
    a, d, c0, c1, port = (np.repeat(v, nz) for v in (a, d, c0, c1, port)); k = np.tile(np.arange(nz), len(first)); i0 = cid[c0, k]; i1 = np.where(c1 >= 0, cid[c1, k], -1)
    V = np.stack([a + k * nP, d + k * nP, d + (k + 1) * nP, a + (k + 1) * nP], 1); R_ = V[:, ::-1]; F = {n: [] for n in ("in", "inletOutlet", "atmosphere", "bed", "walls", "groyne")}
    s = (i0 >= 0) & (i1 >= 0); F["in"].append((np.where((i0 < i1)[:, None], V, R_)[s], np.minimum(i0, i1)[s], np.maximum(i0, i1)[s]))
    s = (c1 < 0) & (i0 >= 0); p = port & (ze[k + 1] < S["port_h"] + 1e-9); F["inletOutlet"].append((V[s & p], i0[s & p])); F["walls"].append((V[s & ~p], i0[s & ~p]))
    s = (c1 >= 0) & (i0 >= 0) & (i1 < 0); F["groyne"].append((V[s], i0[s])); s = (i1 >= 0) & (i0 < 0); F["groyne"].append((R_[s], i1[s]))
    k = np.tile(np.arange(nz + 1), len(Q)); j = np.repeat(np.arange(len(Q)), nz + 1); up = Q[j] + k[:, None] * nP; dn = up[:, ::-1]; below = np.where(k > 0, cid[j, np.maximum(k - 1, 0)], -1); above = np.where(k < nz, cid[j, np.minimum(k, nz - 1)], -1)
    s = (below >= 0) & (above >= 0); F["in"].append((up[s], below[s], above[s])); s = (k == nz) & (below >= 0); F["atmosphere"].append((up[s], below[s]))
    s = (k == 0) & (above >= 0); F["bed"].append((dn[s], above[s])); s = (k > 0) & (below < 0) & (above >= 0); F["groyne"].append((dn[s], above[s]))
    f, ow, ne = (np.concatenate([q[i] for q in F["in"]]) for i in range(3)); o = np.lexsort((ne, ow)); faces, own, ne, pa, st = [f[o]], [ow[o]], ne[o], [], len(f)
    for n in ("inletOutlet", "atmosphere", "bed", "walls", "groyne"):
        f, ow = (np.concatenate([q[i] for q in F[n]]) for i in range(2)); o = np.argsort(ow, kind="stable")
        if len(f): faces.append(f[o]); own.append(ow[o]); pa.append((n, len(f), st)); st += len(f)
    f = np.vstack(faces); own = np.concatenate(own); use = np.unique(f); re_ = np.full(nP * (nz + 1), -1); re_[use] = np.arange(len(use)); P = np.column_stack([np.tile(X, (nz + 1, 1)), np.repeat(ze, nP)])[use]; f = re_[f]
    d = out + "/constant/polyMesh"; os.makedirs(d, exist_ok=True); wlist(d + "/points", "vectorField", [P.astype("<f8")]); wlist(d + "/faces", "faceCompactList", [(4 * np.arange(len(f) + 1)).astype("<i4"), f.ravel().astype("<i4")]); wlist(d + "/owner", "labelList", [own.astype("<i4")]); wlist(d + "/neighbour", "labelList", [ne.astype("<i4")])
    open(d + "/boundary", "w").write(head("polyBoundaryMesh", "boundary") + "%d\n(\n" % len(pa) + "".join("  %s { type %s; nFaces %d; startFace %d; }\n" % (n, "patch" if n in ("inletOutlet", "atmosphere") else "wall", q, s) for n, q, s in pa) + ")\n")
    proc = np.repeat(split_columns(c, act.sum(1), m["nproc"])[:, None], nz, 1)[act]; wlist(out + "/constant/cellDecomposition", "labelList", [proc.astype("<i4")])
    return dict(cells=int(act.sum()), plan=int((lo < nz).sum()), layers=nz, patches={n: q for n, q, _ in pa}, cells_per_proc=[int(v) for v in np.quantile(np.bincount(proc), [0, 1])])


def write_system(out, m):
    w = lambda n, t: open(out + "/system/" + n, "w").write(head("dictionary", n) + t + "\n"); os.makedirs(out + "/system", exist_ok=True); os.makedirs(out + "/constant", exist_ok=True)
    w("controlDict", "application none; startFrom startTime; startTime 0; stopAt endTime; endTime 1; deltaT 1; writeControl timeStep; writeInterval 1; writeFormat binary; writePrecision 10;")
    w("fvSchemes", "ddtSchemes{default Euler;} gradSchemes{default Gauss linear;} divSchemes{default none;} laplacianSchemes{default Gauss linear corrected;} interpolationSchemes{default linear;} snGradSchemes{default corrected;}"); w("fvSolution", "solvers{}")
    w("decomposeParDict", 'numberOfSubdomains %d; method manual; manualCoeffs { dataFile "cellDecomposition"; }   // whole columns, see split_columns()' % m["nproc"])


def main(argv):
    out, S, m = argv[0], dict(SHAPE), dict(MESH)
    for a in argv[1:]:
        new = json.load(open(a)) if a.endswith(".json") else {a.split("=", 1)[0]: a.split("=", 1)[1]}
        for k, v in new.items():
            D = S if k in S else m if k in m else sys.exit("unknown key: " + k)
            if isinstance(v, str) and k != "plan": v = json.loads(v)
            D[k] = v
    if S["port_y"] is None: S["port_y"] = S["W"] / 2
    os.makedirs(out, exist_ok=True); write_system(out, m); json.dump(S, open(out + "/shape.json", "w"), indent=1); json.dump(m, open(out + "/mesh.json", "w"), indent=1)
    ze = z_edges(S, m); h = np.diff(ze) * 1e3; print("%s: %d layers, first %.3f mm, below 2 / 5 / 20 / 55 mm: %s, largest ratio %.3f\n  mm:" % (out, len(h), h[0], " / ".join(str((ze[1:] < v + 1e-5).sum()) for v in (.002, .005, .02, .055)), np.maximum(h[1:] / h[:-1], h[:-1] / h[1:]).max()), *["%.2f" % v for v in h])
    half = is_symmetric(S); X, Q = plan_mesh(out, S, m, half)
    if m["relax"]: X = equalise(X, Q, S, m)
    if half: X, Q = mirror(X, Q, S["port_y"])
    if m["split"]: X, Q = split4(X, Q, S)
    q = np.sqrt(area(X, Q)) * 1e3; info = extrude(out, S, m, X, Q, ze); info.update(symmetric=half, plan_size_mm=[round(float(v), 2) for v in np.quantile(q, [0, .01, .5, .99, 1])]); json.dump(info, open(out + "/info.json", "w"), indent=1); print(" ", info)


if __name__ == "__main__":
    main(sys.argv[1:])
