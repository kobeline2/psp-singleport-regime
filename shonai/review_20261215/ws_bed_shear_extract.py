# ws_bed_shear_extract.py -- read-only extraction of the bed wall shear stress (walls patch, z = 0 faces)
# and the free-surface sample of one written time. Run on the WS; writes only into the output folder given.
# Reading follows ~/bed_shear.py (binary processor fields), vectorised for quad faces.
# usage: python3 ws_bed_shear_extract.py <case> <time> <out.npz>
import sys, re, glob, numpy as np
case, t, out = sys.argv[1], sys.argv[2], sys.argv[3]

def body(s):
    return s[s.index(b'}', s.index(b'FoamFile')) + 1:]

def read_list(s, pos, dtype, ncomp):
    m = re.compile(rb"\n(\d+)\s*\(").search(s, pos)
    n = int(m.group(1)); off = m.end()
    a = np.frombuffer(s, dtype=dtype, count=n * ncomp, offset=off)
    return (a.reshape(n, ncomp) if ncomp > 1 else a), off + a.nbytes + 1

xs, ys, taus = [], [], []
for pdir in sorted(glob.glob(case + '/processor*')):
    pm = pdir + '/constant/polyMesh/'
    pts, _ = read_list(body(open(pm + 'points', 'rb').read()), 0, '<f8', 3)
    b = body(open(pm + 'faces', 'rb').read())
    offs, p = read_list(b, 0, '<i4', 1)
    labs, _ = read_list(b, p, '<i4', 1)
    bnd = open(pm + 'boundary').read()
    m = re.search(r'walls\s*\{[^}]*nFaces\s+(\d+);\s*startFace\s+(\d+);', bnd)
    nf, sf = int(m.group(1)), int(m.group(2))
    if nf == 0:
        continue
    s = open(f'{pdir}/{t}/wallShearStress', 'rb').read()
    j = s.index(b'walls', s.index(b'boundaryField'))
    k = s.index(b'value', j)
    tau, _ = read_list(s, s.index(b'List<vector>', k) + len(b'List<vector>'), '<f8', 3)
    start = offs[sf:sf + nf]
    assert np.all(offs[sf + 1:sf + nf + 1] - start == 4), 'non-quad wall face'
    c = pts[labs[start[:, None] + np.arange(4)]].mean(1)
    bed = c[:, 2] < 1e-6
    xs.append(c[bed, 0]); ys.append(c[bed, 1]); taus.append(tau[bed])
x = np.concatenate(xs); y = np.concatenate(ys); tau = np.concatenate(taus)

surf = np.empty((0, 6))
f = f'{case}/postProcessing/surfSample/{t}/U_freeSurface.raw'
try:
    surf = np.loadtxt(f, comments='#')
except Exception as e:
    print('no surface sample:', e)
np.savez_compressed(out, x=x, y=y, tau=tau, surf=surf)
print(case.split('/')[-1], t, 'bed faces', x.size, 'surf pts', surf.shape,
      'tau*rho median [mPa]', float(np.median(np.linalg.norm(tau, axis=1)) * 1e6))
