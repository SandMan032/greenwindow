"""When does the ML beat simple rules? Compares them by how many hours ahead we look, on 2026.

Run:  python3 scripts/hours_ahead_test.py     (about 2 minutes)
"adj" = the same hour yesterday, plus how much the latest hour differs from yesterday.
"""
import sys; sys.path.insert(0,"scripts")
import numpy as np, pandas as pd, worker_limit_test as t
from sklearn.ensemble import HistGradientBoostingRegressor as H
t.tidy=lambda s:s.sort_index().asfreq('h')
s=t.load_reports(); hr=t.HOUR
def tab(st):
    d=t.table(s,st); d["adj"]=d["copy yesterday"]+d.f4
    return d
ALL=tab(pd.date_range("2025-07-03",s.index[-1]-25*hr,freq="1h")); F=t.FEATURES
rq=s.rolling(28*24,min_periods=300); out=[]
for m in pd.date_range("2026-01-01",s.index[-1],freq="MS"):
    # the start hour itself is finished; only fully past targets are used for training
    tr=ALL[ALL.time<m]; te=ALL[(ALL.start>=m)&(ALL.start<m+pd.offsets.MonthBegin(1))].copy()
    mod=H(max_iter=200,learning_rate=.07,max_depth=5,min_samples_leaf=100,random_state=0).fit(tr[F],tr.actual-tr["copy yesterday"])
    te["ML"]=te["copy yesterday"]+mod.predict(te[F]); out.append(te)
r=pd.concat(out)
for n,q in {"low":.05,"busy":.8,"high":.95}.items(): r[n]=rq.quantile(q).reindex(r.start).values
r=r.dropna(); a=t.limit(r.actual,r); K=["copy yesterday","adj","last week, level-adjusted","ML"]
E=pd.DataFrame({k:(t.limit(r[k],r)-a).abs() for k in K}); 
print("all starts, by hours ahead"); print(E.groupby(r.f9).mean().loc[[1,2,3,4,6,8,12,18,24]].round(2).to_string())
e=r.start.dt.hour==18; print("\nplan at 18:00, whole day"); print(E[e].mean().round(2).to_string())
# next hour only, by month
n=r.f9==1; print("\nnext hour, by month"); print(E[n].groupby(r.time[n].dt.month).mean()[["adj","ML"]].round(2).T.to_string())
print("busy missed next hour",{k:round(100*(r[k]<r.busy)[n&(r.actual>=r.busy)].mean(),1) for k in ["adj","ML"]})
