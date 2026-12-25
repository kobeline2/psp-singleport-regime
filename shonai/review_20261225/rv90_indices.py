# rv90_indices.py -- 2026-12-25 quick check (read-only). Outflow/inflow band metrics by level and band,
# and rank correlation between indices. Usage: python -X utf8 rv90_indices.py <path to review_20261215/out>
import csv, sys, numpy as np
from collections import defaultdict
def rd(p):
    with open(p,encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def fl(x):
    try: return float(x)
    except: return float('nan')
bm=rd("H:/local/derived/metrics/band_metrics.csv")
a,b=0.055,0.11
def rng(v,k=1.0):
    v=[x*k for x in v if x==x]; return f"{min(v):.3g}-{max(v):.3g}" if v else "-"
for mode in ['outflow','inflow']:
    print("==",mode)
    g=defaultdict(list)
    for r in bm:
        if r['mode']==mode: g[(r['flow_level'],r['band_id'])].append(r)
    for k in sorted(g, key=lambda t:(['low','medium','high'].index(t[0]),t[1])):
        rs=g[k]; Up=fl(rs[0]['nominal_Q_Lps'])/1000/(a*b)
        print(k, "En",rng([fl(r['E_mean'])/Up**2 for r in rs]), "snr",rng([fl(r['E_snr']) for r in rs]), "res",sum(int(fl(r['E_resolved'])) for r in rs),
              "spd_mm",rng([fl(r['mean_speed_mean']) for r in rs],1000),"phi",rng([fl(r['phi_lv_mean']) for r in rs]),
              "Iasym",rng([fl(r['I_asym_mean']) for r in rs]),"Icirc",rng([fl(r['I_circ_mean']) for r in rs]),"Irot",rng([fl(r['I_rot_mean']) for r in rs]),"Iunst",rng([fl(r['I_unst']) for r in rs]))
out=sys.argv[1]
gr={r['run_id']:r for r in rd(out+"/gyre_runs.csv")}
wz={r['run_id']:r for r in rd(out+"/weak_zone_location.csv")}
rows=[]
print("== per run (B4)")
cols=['E_n','phi','Iasym','absIc','Irot','org','absSI','weak','Iunst']
for r in bm:
    if r['mode']=='inflow' and r['band_id']=='B4':
        Up=fl(r['nominal_Q_Lps'])/1000/(a*b); id=r['run_id']
        d=dict(E_n=fl(r['E_mean'])/Up**2,phi=fl(r['phi_lv_mean']),Iasym=fl(r['I_asym_mean']),absIc=abs(fl(r['I_circ_mean'])),Irot=fl(r['I_rot_mean']),
               absSI=abs(fl(gr[id]['SI_deep'])),weak=fl(wz[id]['weak_all']),Iunst=fl(r['I_unst']))
        d['org']=d['absIc']/d['Irot']; rows.append(d)
        g_=gr[id]; w=wz[id]
        print(id,r['flow_level'],"SI0 %.2f SId %.2f hf %s Gq %.2f dyjet %.3f yjstd %.3f bhalf %.3f core(%.2f,%.2f) weak %.2f shC %.2f shCor %.3f shPO %.2f | En %.3f phi %.2f Ias %.2f Ic %+.4f Irot %.3f org %.2f Iun %.3f q %.3f"%(
            fl(g_['SI_start']),fl(g_['SI_deep']),g_['h_form_SI06_mm'][:5],fl(g_['Gq_deep']),fl(g_['dyjet_deep_m']),fl(g_['yjet_std_deep_m']),fl(g_['bhalf_deep_m']),
            fl(w['core_x']),fl(w['core_y']),fl(w['weak_all']),fl(w['share_core']),fl(w['share_corners']),fl(w['share_portOppWide']),
            d['E_n'],d['phi'],d['Iasym'],fl(r['I_circ_mean']),d['Irot'],d['org'],d['Iunst'],fl(r['q_actual_Lps_mean'])))
def rank(v):
    o=np.argsort(v); r=np.empty(len(v)); r[o]=np.arange(len(v)); return r
M=np.array([[d[c] for c in cols] for d in rows]); R=np.apply_along_axis(rank,0,M)
C=np.corrcoef(R.T)
print("== Spearman (12 runs, B4):",cols)
for i,c in enumerate(cols): print(f"{c:6s}"," ".join(f"{x:+.2f}" for x in C[i]))
