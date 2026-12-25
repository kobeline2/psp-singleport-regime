# rv92_discharge_formation.py -- 2026-12-25 quick check (read-only). Measured discharge (55-100 mm), start state and
# formation depth per inflow run. Usage: python -X utf8 rv92_discharge_formation.py <path to review_20261215/out>
import csv, sys, numpy as np
def rd(p):
    with open(p,encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def fl(x):
    try: return float(x)
    except: return float('nan')
out=sys.argv[1]
gr={r['run_id']:r for r in rd(out+"/gyre_runs.csv")}
date={1:'4/16',2:'4/20',3:'4/21',4:'4/22',5:'4/16',6:'4/20',7:'4/21',8:'4/22',9:'4/16',10:'4/20',11:'4/21',12:'4/22'}
A=5.7918
for n in range(1,13):
    run=f"R{n:04d}"; fm=rd(f"H:/local/derived/metrics/{run}/frame_metrics.csv")
    t=np.array([fl(r['time_s']) for r in fm]); h=np.array([fl(r['depth_m']) for r in fm])
    # moving average 30 s
    dt=np.median(np.diff(t)); w=max(1,int(30/dt)); hs=np.convolve(h,np.ones(w)/w,mode='same')
    t55=t[np.argmax(hs>=0.0545)]; t100=t[np.argmax(h>=0.0995)] if (h>=0.0995).any() else t[-1]; h_end=h[-1] if not (h>=0.0995).any() else 0.1
    Q55=A*(h_end-0.055)/(t100-t55)*1000
    g=gr[run]
    print(run,g['level'],date[n],"Q55=%.3f L/s"%Q55,"SI0=%+.2f"%fl(g['SI_start']),"hform=%s"%g['h_form_SI06_mm'][:5],"SIdeep=%+.2f"%fl(g['SI_deep']),"Gq=%.2f"%abs(fl(g['Gq_deep'])),"Urms=%.2f cm/s"%(fl(g['Urms_deep'])*100))
