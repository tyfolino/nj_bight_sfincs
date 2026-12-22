"""Round 2. F = inverse-distance mean of the nearest soundings IN THE SAME depth area (no contours), else B. H = F in narrow areas (2 x area / perimeter < W), C elsewhere.
Same held-out points as score_rules.py, split by the width of the depth area."""
import sys, numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio
sys.path.insert(0,"logs/chart_rule_2026-12-21"); import score_rules as Q
from scipy.spatial import cKDTree
from scipy.interpolate import LinearNDInterpolator
S=Q.S
def idw(g,so,area,x,y,k=6):
    out=np.full(len(x),np.nan); by=so.groupby("area").indices; sx=so[["x","y"]].values; sd=so.d.values
    for a,ix in pd.Series(np.arange(len(x))).groupby(np.asarray(area)).indices.items():
        if a not in by: continue
        p=by[a]; n=min(k,len(p)); d,i=cKDTree(sx[p]).query(np.c_[x[ix],y[ix]],k=n); d=d.reshape(len(ix),n); i=i.reshape(len(ix),n); w=1/np.maximum(d,1.)**2; out[ix]=(w*sd[p][i]).sum(1)/w.sum(1)
    return out
def setup():
    g=gpd.read_parquet(S+"areas.parquet"); g["width"]=2*g.area/g.length; so=pd.read_parquet(S+"soundings.parquet").reset_index(drop=True); u=pd.read_parquet(S+"tinpts.parquet"); return g,so,LinearNDInterpolator(u[["x","y"]].values,u.d.values)
def rules(g,so,F,x,y,W=300.):
    a=Q.finest(g,x,y); q=g.loc[np.maximum(a,0)].reset_index(drop=True); t=F(x,y); t=np.where(np.isfinite(t),t,q.B); r=pd.DataFrame(dict(area=a,kind=q.kind,d1=q.DRVAL1,hi=q.hi,width=q.width,nsnd=q.nsnd,A=q.DRVAL1,B=q.B)); dr=(q.kind=="DRGARE").values
    r["C"]=np.clip(t,q.DRVAL1,q.hi); f=idw(g,so,a,x,y); r["F"]=np.where(np.isfinite(f),np.maximum(f,q.DRVAL1),q.B); r.loc[dr,"C"]=q.DRVAL1[dr]
    for w in (150,300,600): r[f"H{w}"]=np.where((r.width<w)|dr,r.F,r.C)
    r.loc[a<0,["A","B","C","F","H150","H300","H600"]]=np.nan; return r
if __name__=="__main__":
    g,so,F=setup(); t=pd.read_parquet(S+"eval.parquet")[["x","y","eh","bt","mllw"]]; t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); r=rules(g,so,F,t.x.values,t.y.values); r["ref"]=t.eh.fillna(t.bt); r["src"]=np.where(t.eh.notna(),"eHydro","BlueTopo"); r["mllw"]=t.mllw; r["x"],r["y"]=t.x,t.y
    r=r[(r.kind=="DEPARE")&(r.d1<=6)]; r["wc"]=pd.cut(r.width,[0,75,150,300,600,1e9],labels=["<75","75-150","150-300","300-600",">600"])
    def line(w,nm):
        o=[nm,len(w)]
        for c in ("A","B","C","F","H150","H300","H600"): e=w.mllw-w[c]-w.ref; o+=[f"{e.median():+.2f}/{(e**2).mean()**.5:.2f}"]
        return o
    L=[]
    for s in ("BlueTopo","eHydro"):
        w=r[r.src==s]; L.append(line(w,s+" all"))
        for k,v in w.groupby("wc",observed=True): L.append(line(v,f"{s} width {k} m"))
        v=w[(w.hi-w.d1)>5]; L.append(line(v,s+" range > 5 m")); L.append(line(v[v.width<300],s+" range>5, width<300"))
    print("shallow depth areas (DRVAL1 <= 6 m): median error / RMSE, + = too shallow"); print(pd.DataFrame(L,columns=["set","n","A now","B mid","C tin","F snd","H150","H300","H600"]).to_string(index=False))
    # the rivers
    q=np.load("/scratch/tpj8/nybays_3v2_2026-12-21/beds25.npz"); T=rasterio.Affine(*q["T3"]); a3,b2=q["a3"],q["b2"]; from pyproj import Transformer; ll=Transformer.from_crs(4326,32618,always_xy=True)
    P=Q.P; rs=[rasterio.open(p) for p in (P+"r3_enc.tif",P+"r3_ehydro.tif",P+"r3_bluetopo.vrt",Q.O+"/datums/mllw_navd88_nj3r.tif")]
    A={"Hackensack km4-7":(-74.105,-74.065,40.755,40.780),"Hackensack mid":(-74.075,-74.02,40.785,40.835),"Hackensack .835-.86":(-74.06,-74.02,40.835,40.86),"Hackensack upper":(-74.06,-74.02,40.86,40.92),"Passaic":(-74.17,-74.11,40.73,40.86),"Raritan R":(-74.38,-74.29,40.48,40.52),"Maurice":(-75.05,-74.99,39.32,39.38),"Cohansey":(-75.33,-75.28,39.36,39.40),"Schuylkill":(-75.21,-75.17,39.93,39.97),"Mullica":(-74.58,-74.52,39.57,39.61)}
    print("\nmedian bed (m NAVD88) where a chart depth exists, no survey does, and 2.x is below -1 m"); L=[]; rng=np.random.default_rng(0)
    for nm,(l0,l1,p0,p1) in A.items():
        x,y=ll.transform([l0,l1,l0,l1],[p0,p0,p1,p1]); c,rr=~T*(np.array(x),np.array(y)); i,j=np.mgrid[int(min(rr)):int(max(rr)),int(min(c)):int(max(c))]; i,j=i.ravel(),j.ravel(); k=np.nonzero(b2[i,j]<-1)[0]; k=k if len(k)<3000 else rng.choice(k,3000,replace=False); i,j=i[k],j[k]; X,Y=T*(j+.5,i+.5)
        E,H,K,M=[np.where((z:=np.array([v[0] for v in d.sample(list(zip(X,Y)))],float))==d.nodata,np.nan,z) for d in rs]; ok=np.isfinite(E)&~np.isfinite(H)&~np.isfinite(K); X,Y,M=X[ok],Y[ok],M[ok]; w=rules(g,so,F,X,Y); md=lambda v:round(float(np.nanmedian(v)),2) if len(v) else np.nan
        L.append((nm,ok.sum(),md(a3[i,j][ok]),*[md(M-w[c].values) for c in ("A","C","F","H300")],md(b2[i,j][ok]),round(float((w.nsnd>0).mean()),2) if len(w) else np.nan))
    print(pd.DataFrame(L,columns="reach n 3.0_now A C F H300 2.x share_with_soundings".split()).to_string(index=False))
