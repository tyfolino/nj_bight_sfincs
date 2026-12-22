"""Areas WITHOUT soundings: which fallback? d1 + min(half range, cap), by range class. Plus rule F in DEEP areas and the number of neighbours k."""
import sys, numpy as np, pandas as pd
sys.path.insert(0,"logs/chart_rule_2026-12-21"); import score_rules as Q, score2 as R
g,so,F=R.setup(); t=pd.read_parquet(Q.S+"eval.parquet")[["x","y","eh","bt","mllw"]]; t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); r=R.rules(g,so,F,t.x.values,t.y.values); r["ref"]=t.eh.fillna(t.bt); r["mllw"]=t.mllw; r["tile"]=(t.x//2000)*10000+t.y//2000; r["band"]=g.band.reindex(r.area).values
f=lambda e:f"{e.median():+.2f}/{(e**2).mean()**.5:.2f}"
w=r[(r.kind=="DEPARE")&(r.nsnd==0)&(r.d1<=6)].copy(); w["rng"]=pd.cut(w.hi-w.d1,[0,1,2,4,8,99]); L=[]
for k,v in list(w.groupby("rng",observed=True))+[("all",w)]+[("d1<=0",w[w.d1<=0]),("d1<=0 & range>8",w[(w.d1<=0)&(w.hi-w.d1>8)])]:
    L.append((str(k),len(v),v.tile.nunique(),str(sorted(v.band.dropna().unique().astype(int))),*[f(v.mllw-v.d1-np.minimum((v.hi-v.d1)/2,c)-v.ref) for c in (0,.5,1,1.5,2,3,99)],f(v.mllw-v.C-v.ref)))
print("no soundings: median err / RMSE by cap"); print(pd.DataFrame(L,columns="range n tiles bands cap0 cap.5 cap1 cap1.5 cap2 cap3 nocap C".split()).to_string(index=False))
d=r[(r.kind=="DEPARE")&(r.d1>6)]; print("\nDEEP areas: A",f(d.mllw-d.A-d.ref)," C",f(d.mllw-d.C-d.ref)," F",f(d.mllw-d.F-d.ref),len(d))
s=r[(r.kind=="DEPARE")&(r.d1<=6)&(r.nsnd>0)]
for k in (1,3,6,12): z=R.idw(g,so,s.area.values,t.x.values[s.index],t.y.values[s.index],k); print("k",k,f(s.mllw-np.maximum(z,s.d1)-s.ref),len(s))
