"""How often should the model be retrained? Tested on 2026.

Run:  python3 scripts/retrain_often_test.py          (about 2 minutes)
      python3 scripts/retrain_often_test.py daily    (adds daily retraining, much slower)
"""
import sys,time; sys.path.insert(0,"scripts")
import numpy as np, pandas as pd, worker_limit_test as t
from sklearn.ensemble import HistGradientBoostingRegressor as H
t.tidy=lambda s:s.sort_index().asfreq('h')
s=t.load_reports()
ALL=t.table(s,pd.date_range('2025-07-03',s.index[-1]-25*t.HOUR,freq='3h'))
days=pd.date_range('2025-12-31 18:00',s.index[-1]-24*t.HOUR,freq='24h'); T=t.table(s,days)
rq=s.rolling(28*24,min_periods=300)
for n,q in {'low':.05,'busy':.8,'high':.95}.items(): T[n]=rq.quantile(q).reindex(T['start']).values
def go(name,cuts):
    t0=time.time(); parts=[]
    for i,c in enumerate(cuts):
        e=cuts[i+1] if i+1<len(cuts) else pd.Timestamp('2100-01-01')
        te=T[(T['start']>=c)&(T['start']<e)]
        if te.empty: continue
        tr=ALL[ALL['time']<c]     # only hours already finished when we train
        m=H(max_iter=200,learning_rate=.07,max_depth=5,min_samples_leaf=100,random_state=0).fit(tr[t.FEATURES],tr['actual']-tr['copy yesterday'])
        te=te.copy(); te['ML']=te['copy yesterday']+m.predict(te[t.FEATURES]); parts.append(te)
    r=pd.concat(parts); x=t.score(r); e=x['worker-limit error']; print(f"{name:22} trainings {len(parts):3}  limit err {e['ML']:.3f}  GW {x['forecast error GW']['ML']:.2f}  busy missed {x['busy hours missed %']['ML']:.1f}%  better than rule {100*(1-e['ML']/e[t.RULES].min()):.0f}%  [{time.time()-t0:.0f}s]",flush=True)
a=pd.Timestamp('2025-12-31 18:00'); end=days[-1]
go('once, never again',[a]); go('every 3 months',list(pd.date_range(a,end,freq='91D')))
go('every 4 weeks',list(pd.date_range(a,end,freq='28D'))); go('every week',list(pd.date_range(a,end,freq='7D')))
if len(sys.argv)>1: go('every day',list(pd.date_range(a,end,freq='1D')))
