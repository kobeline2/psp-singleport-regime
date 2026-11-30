# Read-only: horizontal velocity at the 15 thread-needle points from an existing CFD case.
# For each point it reports three levels: bed layer (z 2.5 mm), z = 30 mm (the thread height) and the top wet layer.
# The needle grid is x 0.5/1.0/1.5/2.0/2.5 m, y 0.5/1.0/1.5 m (experiment).
# Mapping: the experiment's jet bends to the image-top side, and the CFD jet (S51) bends to +y.
# So the experiment row y_e maps to CFD y = 1.962 - y_e (assumption).
import sys, glob, re, numpy as np
case, cc = sys.argv[1], sys.argv[2]
times = sys.argv[3:]

def read(path, vec=False):
    s = open(path, 'rb').read()
    m = re.search(rb'internalField\s+nonuniform\s+List<(scalar|vector)>\s*(\d+)\s*\(', s)
    n = int(m.group(2)); c = 3 if vec else 1
    a = np.frombuffer(s, dtype='<f8', count=n * c, offset=m.end())
    return a.reshape(n, 3) if vec else a

procs = sorted(p.split('/')[-1] for p in glob.glob(case + '/processor*'))
X, Y, Z = [np.concatenate([read(f'{cc}/C{a}_{p}') for p in procs]) for a in 'xyz']
inb = X > 0
pts = [(xe, ye) for ye in (0.5, 1.0, 1.5) for xe in (0.5, 1.0, 1.5, 2.0, 2.5)]
R = 0.03  # horizontal averaging radius [m]

def ang(u, v):
    return np.degrees(np.arctan2(v, u))

for t in times:
    A = np.concatenate([read(f'{case}/{p}/{t}/alpha.water') for p in procs])
    U = np.concatenate([read(f'{case}/{p}/{t}/U', True) for p in procs])
    # water depth: water volume in the basin / plan area, using the cells of one central column
    col = inb & (np.abs(X - 1.5) < 0.01) & (np.abs(Y - 0.98) < 0.01)
    zc = np.unique(np.round(Z[col], 5)); dz = np.diff(zc).min() if len(zc) > 1 else 0.005
    h = sum(A[col & (np.abs(Z - z) < 1e-5)].mean() * dz for z in zc)
    print(f'\n=== t = {t} s  (depth h ~ {h*100:.1f} cm at x1.5 centre)')
    print(' xe   ye  | bed: speed dir | z30: speed dir | top(z,mm): speed dir | dDir(z30-top)')
    for xe, ye in pts:
        yc = 1.962 - ye
        near = inb & ((X - xe) ** 2 + (Y - yc) ** 2 < R ** 2)
        out = []
        for zsel in ('bed', 'z30', 'top'):
            if zsel == 'bed':
                lay = near & (Z < 0.005)
            elif zsel == 'z30':
                lay = near & (Z > 0.025) & (Z < 0.035)
            else:
                wet = near & (A > 0.5)
                ztop = Z[wet].max()
                lay = near & (np.abs(Z - ztop) < 1e-4)
            u, v = U[lay, 0].mean(), U[lay, 1].mean()
            # report v in the experiment frame (mirror y): v_e = -v
            out.append((np.hypot(u, v) * 100, ang(u, -v), Z[lay].mean() * 1000))
        d = (out[1][1] - out[2][1] + 180) % 360 - 180
        print(f' {xe:.1f}  {ye:.1f} | {out[0][0]:5.2f} {out[0][1]:5.0f} | {out[1][0]:5.2f} {out[1][1]:5.0f} | '
              f'({out[2][2]:4.0f}) {out[2][0]:5.2f} {out[2][1]:5.0f} | {d:5.0f}')
