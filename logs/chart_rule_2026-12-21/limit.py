"""Distance rule, scored with the BUILT vectors (every area with its own band's soundings): (a) the finest chart at each survey point, (b) the coarse charts (band <= 3) forced at every survey point, which is
what fills the unsurveyed creeks. N = no limit, H = hard 1 km (beyond: capped midpoint), S = soundings and the midpoint weighted by w = 1 / (1 + (d/1 km)^4), d = nearest sounding."""
import numpy as np, pandas as pd, geopandas as gpd, shapely
from scipy.spatial import cKDTree
P="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/2012_chart/"; S="/scratch/tpj8/chart_rule_2026-12-21/"
g=gpd.read_parquet(P+"r3_enc_polys.parquet"); s=pd.read_parquet(P+"r3_enc_soundings.parquet"); by=s.groupby("area").indices; sx=s[["x","y"]].values; sd=s.depth.values
t=pd.read_parquet(S+"eval.parquet")[["x","y","eh","bt","mllw"]]; t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); t["ref"]=t.eh.fillna(t.bt); rng=np.random.default_rng(1)
tree=shapely.STRtree(shapely.points(t.x.values,t.y.values))
def score(gg,nm):
    ia,ip=tree.query(gg.geometry.values,predicate="intersects"); q=pd.DataFrame(dict(p=ip,a=gg.area_no.values[ia],band=gg.band.values[ia],dr=(gg.kind=="DRGARE").values[ia])).sort_values(["p","band","dr"]).drop_duplicates("p",keep="last")
    q=q[~q.dr].reset_index(drop=True); d1=g.drval1.values[q.a]; d2=g.drval2.values[q.a]; fb=d1+np.minimum(np.where(d2>d1,(d2-d1)/2,0),2.); X=t[["x","y"]].values[q.p]; v=np.full(len(q),np.nan); dn=np.full(len(q),np.inf)
    for a,ix in q.groupby("a").indices.items():
        if a not in by: continue
        b=by[a]; n=min(6,len(b)); d,i=cKDTree(sx[b]).query(X[ix],k=n); d=d.reshape(-1,n); w=1/np.maximum(d,1)**2; v[ix]=np.maximum((w*sd[b][i.reshape(-1,n)]).sum(1)/w.sum(1),d1[ix]); dn[ix]=d[:,0]
    w=1/(1+(dn/1000)**4); w=np.where(np.isfinite(v),w,0); r=pd.DataFrame(dict(A=d1,mid=fb,N=np.where(np.isfinite(v),v,fb),H=np.where((dn<=1000)&np.isfinite(v),v,fb),S=w*np.nan_to_num(v)+(1-w)*fb)); e=r.rsub(t.mllw.values[q.p],axis=0).sub(t.ref.values[q.p],axis=0)
    z=t.ref.values[q.p]; f=lambda x:f"{x.median():+.2f}/{(x**2).mean()**.5:.2f}"; print(nm); L=[]
    for lab,m in (("all",z<9),("survey 0 to -6 m",z>-6),("survey < -6 m",z<=-6),("area from 0 m or drying",d1<=0),("  .. nearest <1 km",(d1<=0)&(dn<1000)),("  .. 1-3 km",(d1<=0)&(dn>=1000)&(dn<3000)),("  .. > 3 km",(d1<=0)&(dn>=3000)&np.isfinite(dn))):
        L.append((lab,int(m.sum()),*[f(e[c][m]) for c in e],f"{(e.N[m]<-3).mean():.1%}",f"{(e.H[m]<-3).mean():.1%}",f"{(e.S[m]<-3).mean():.1%}"))
    print(pd.DataFrame(L,columns="set n A mid N H S N>3m_deep H>3m_deep S>3m_deep".split()).to_string(index=False),"\n")
score(g,"(a) finest chart"); score(g[g.band<=3],"(b) coarse charts (band <= 3) forced everywhere")
