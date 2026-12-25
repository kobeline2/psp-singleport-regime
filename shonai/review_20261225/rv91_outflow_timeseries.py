# rv91_outflow_timeseries.py -- 2026-12-25 quick check (read-only). E/phi_lv rank correlation over 48 inflow run-bands,
# and frame-mean surface speed of outflow runs in time bins. Usage: python -X utf8 rv91_outflow_timeseries.py
import csv, numpy as np
def rd(p):
    with open(p,encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def fl(x):
    try: return float(x)
    except: return float('nan')
bm=rd("H:/local/derived/metrics/band_metrics.csv"); a,b=0.055,0.11
x=[];y=[]
for r in bm:
    if r['mode']=='inflow':
        Up=fl(r['nominal_Q_Lps'])/1000/(a*b); x.append(fl(r['E_mean'])/Up**2); y.append(fl(r['phi_lv_mean']))
def rank(v):
    o=np.argsort(v); r=np.empty(len(v)); r[o]=np.arange(len(v)); return r
print("inflow 48 run-bands: Spearman(E/Up2, phi_lv) = %.3f ; Pearson(log E_n, phi) = %.3f"%(np.corrcoef(rank(x),rank(y))[0,1], np.corrcoef(np.log(x),y)[0,1]))
A=5.7918
for run in ['R0013','R0016','R0017','R0020','R0021','R0022','R0023','R0024']:
    fm=rd(f"H:/local/derived/metrics/{run}/frame_metrics.csv")
    k=list(fm[0].keys())
    tk=[c for c in k if c.lower() in('t_s','time_s','t')][0] if any(c.lower() in('t_s','time_s','t') for c in k) else k[1]
    t=np.array([fl(r[tk]) for r in fm]); E=np.array([fl(r['E']) for r in fm]); sp=np.array([fl(r['mean_speed']) for r in fm])
    hk=[c for c in k if 'depth' in c.lower()]
    h=np.array([fl(r[hk[0]]) for r in fm]) if hk else np.full(len(t),np.nan)
    t=t-np.nanmin(t)
    edges=[0,30,60,120,180,300,450,600,900,1200,1800,3000]
    s=[]
    for i in range(len(edges)-1):
        m=(t>=edges[i])&(t<edges[i+1])
        if m.sum()>5: s.append(f"{edges[i]}-{edges[i+1]}s: {np.nanmean(sp[m])*1000:.2f}mm/s h={np.nanmean(h[m])*1000:.0f}")
    print(run, tk, hk[:1], " | ".join(s))
