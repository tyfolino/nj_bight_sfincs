"""How far may a sounding speak? Held-out error of F (soundings of the area) and of the no-sounding fallback, by distance to the area's nearest sounding, by chart band and range."""
import sys, numpy as np, pandas as pd
sys.path.insert(0,"logs/chart_rule_2026-12-21"); import score_rules as Q, score2 as R
from scipy.spatial import cKDTree
g,so,F=R.setup(); t=pd.read_parquet(Q.S+"eval.parquet")[["x","y","eh","bt","mllw"]]; t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); r=R.rules(g,so,F,t.x.values,t.y.values); r["ref"]=t.eh.fillna(t.bt); r["mllw"]=t.mllw; r["band"]=g.band.reindex(r.area).values; r["tile"]=(t.x//2000)*10000+t.y//2000
r["x"],r["y"]=t.x,t.y; r=r[(r.kind=="DEPARE")&(r.nsnd>0)].copy(); r["dist"]=np.nan; by=so.groupby("area").indices; xy=so[["x","y"]].values
for a,ix in r.groupby("area").indices.items(): r.iloc[ix,r.columns.get_loc("dist")]=cKDTree(xy[by[a]]).query(r[["x","y"]].values[ix])[0]
r["G"]=r.d1+np.minimum((r.hi-r.d1)/2,2.0); f=lambda e:f"{e.median():+.2f}/{(e**2).mean()**.5:.2f}"
def tab(w,by):
    print(pd.DataFrame([(str(k),len(v),v.tile.nunique(),f(v.mllw-v.d1-v.ref),f(v.mllw-v.G-v.ref),f(v.mllw-v.F-v.ref),f"{((v.mllw-v.F-v.ref)<-3).mean():.1%}") for k,v in w.groupby(by,observed=True) if len(v)>20],columns="bin n tiles A fallback F F_>3m_too_deep".split()).to_string(index=False),"\n")
r["db"]=pd.cut(r.dist,[0,100,200,300,500,750,1000,1500,2000,3000,5000,1e6]); s=r[r.d1<=6]
print("SHALLOW areas by distance to the nearest sounding (m): median/RMSE, + = too shallow"); tab(s,"db"); print("shallow, range > 5 m"); tab(s[(s.hi-s.d1)>5],"db"); print("by band"); tab(s,["band","db"]); print("DEEP areas"); tab(r[r.d1>6],"db")
for L in (250,500,750,1000,1500,2000,3000,1e9):
    z=np.where(r.dist<=L,r.F,r.G); e=(r.mllw-z-r.ref); q=r.d1<=6; print(f"limit {L:.0f} m: shallow {f(e[q])}  deep {f(e[~q])}  shallow points kept {(r.dist[q]<=L).mean():.0%}")
# the faults themselves
for nm,lo,la in (("Mullica",-74.527,39.576),("Great Bay",-74.482,39.593),("Fresh Kills",-74.189,40.578),("Cohansey-side",-75.363,39.353),("off Lewes",-74.943,38.683)):
    from pyproj import Transformer; x,y=Transformer.from_crs(4326,32618,always_xy=True).transform(lo,la); a=Q.finest(g,np.array([x]),np.array([y]))[0]
    if a<0: print(nm,"no area"); continue
    q=g.loc[a]; dd=np.sort(np.hypot(xy[by[a]][:,0]-x,xy[by[a]][:,1]-y)) if a in by else [np.nan]; print(f"{nm}: band {q.band} {q.kind} {q.DRVAL1}-{q.hi} m, {q.nsnd:.0f} soundings, nearest {dd[0]:.0f} m, area {g.geometry[a].area/1e6:.0f} km2")
