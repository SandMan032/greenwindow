"""Does more history help the ML against the smartest simple rule we found? Tested on 2026.

Run:  python3 scripts/older_data_test.py      (about 2 minutes, needs data/raw/grid-india)
Rule: copy yesterday; on Sunday and Monday add the usual weekday change from the last 4 weeks.
"""
import sys; sys.path.insert(0,'scripts')
import numpy as np, pandas as pd, worker_limit_test as t
from sklearn.ensemble import HistGradientBoostingRegressor as G
t.tidy=lambda s:s.sort_index().asfreq('h'); H=t.HOUR
new=t.load_reports()
import window_choice_test as w
old=(w.load()["net"]/1000).sort_index(); old=old[old.index<new.index[0]]
def tab(s,st):
    d=t.table(s,st); p=lambda h:s.reindex(d.time-h*H).values
    d["step"]=np.nanmean([p(168*k)-p(168*k+24) for k in range(1,5)],axis=0)
    d["rule"]=d["copy yesterday"]+np.where(d.time.dt.dayofweek.isin([6,0]),d.step,0)
    return d.dropna()
rq=new.rolling(28*24,min_periods=300)
def run(name,s,frm,feats,base):
    A=tab(s,pd.date_range(frm,s.index[-1]-25*H,freq="3h")); out=[]
    for m in pd.date_range("2026-01-01",s.index[-1],freq="MS"):
        tr=A[A.time<m]; te=A[(A.start.dt.hour==18)&(A.start>=m-6*H)&(A.start<m+pd.offsets.MonthBegin(1)-6*H)].copy()
        k=dict(max_iter=200,learning_rate=.07,max_depth=5,min_samples_leaf=100,random_state=0)
        te["ML"]=te[base]+G(**k).fit(tr[feats],tr.actual-tr[base]).predict(te[feats]); out.append(te)
    r=pd.concat(out)
    for n,q in {"low":.05,"busy":.8,"high":.95}.items(): r[n]=rq.quantile(q).reindex(r.start).values
    r=r.dropna(subset=["low","high","ML"]); a=t.limit(r.actual,r); b=r.actual>=r.busy
    E=pd.DataFrame({k:(t.limit(r[k],r)-a).abs() for k in ("rule","ML")}); mo=E.groupby(r.start.add(6*H).dt.month).mean()
    h1=r.time<"2026-07-01"
    print(f"{name:42} n{len(r)} rule {E.rule.mean():.2f} ML {E.ML.mean():.2f} ({100*(1-E.ML.mean()/E.rule.mean()):.0f}%) H1 {100*(1-E.ML[h1].mean()/E.rule[h1].mean()):.0f}% H2 {100*(1-E.ML[~h1].mean()/E.rule[~h1].mean()):.0f}% months {(mo.ML<mo.rule).sum()}/12 missed rule {100*(r.rule<r.busy)[b].mean():.0f} ML {100*(r.ML<r.busy)[b].mean():.0f}",flush=True)
F=t.FEATURES
run("as planned",new,"2025-07-03",F,"copy yesterday")
run("+ weekday clue",new,"2025-07-25",F+["step"],"copy yesterday")
if True:
    s=pd.concat([old,new]); s=s[~s.index.duplicated(keep="last")].sort_index().asfreq("h")
    for frm in ("2024-01-01","2021-10-01"):
        run(f"+ older data from {frm[:4]}",s,frm,F,"copy yesterday")
        run(f"+ older data from {frm[:4]} + weekday clue",s,frm,F+["step"],"copy yesterday")
