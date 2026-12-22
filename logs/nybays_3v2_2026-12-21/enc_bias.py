"""Is the ENC rule (z = MLLW - DRVAL1, the SHALLOW limit of a depth area) biased? Compare with the surveys (eHydro, dated BlueTopo) where both exist, 2012 products,
and with the range midpoint (DRVAL1 + DRVAL2) / 2. Random points inside chart polygons; one point per ~polygon-weighted area draw."""
import glob, os, numpy as np, pandas as pd, geopandas as gpd, pyogrio, rasterio
from concurrent.futures import ProcessPoolExecutor
os.environ["OGR_S57_OPTIONS"]="SPLIT_MULTIPOINT=ON,RETURN_PRIMITIVES=OFF,UPDATES=APPLY,LNAM_REFS=OFF"
O="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r"; P=O+"/products/2012/"
def cell(f):
    r=[]
    for l in ("DEPARE","DRGARE"):
        try: v=pyogrio.read_dataframe(f,layer=l,bbox=(-75.9,38.5,-73.5,41.3),columns=["DRVAL1","DRVAL2"])
        except Exception: continue
        v=v[v.geom_type.isin(["Polygon","MultiPolygon"])].copy()
        if len(v): v["kind"]=l; v["band"]=int(os.path.basename(f)[2]); r.append(v)
    return pd.concat(r) if r else None
if __name__=="__main__":
    fs={os.path.basename(f):f for f in sorted(glob.glob(O+"/raw/enc/extracted/**/*.000",recursive=True))}
    with ProcessPoolExecutor(12) as ex: g=[x for x in ex.map(cell,fs.values(),chunksize=4) if x is not None]
    g=gpd.GeoDataFrame(pd.concat(g,ignore_index=True),crs=4326).to_crs(32618)
    for c in ("DRVAL1","DRVAL2"): g[c]=pd.to_numeric(g[c],errors="coerce")
    print(len(g),"polygons")
    rng=np.random.default_rng(1)
    with rasterio.open(P+"r3_enc.tif") as E, rasterio.open(P+"r3_ehydro.tif") as H, rasterio.open(P+"r3_bluetopo.vrt") as B, rasterio.open(O+"/datums/mllw_navd88_nj3r.tif") as M:
        f=8; e=E.read(1,out_shape=(E.height//f,E.width//f)); T=E.transform*rasterio.Affine.scale(E.width/(E.width//f),E.height/(E.height//f)); ok=np.argwhere((e!=E.nodata)&np.isfinite(e)); k=ok[rng.choice(len(ok),min(120000,len(ok)),replace=False)]
        x,y=T*(k[:,1]+.5,k[:,0]+.5); xy=sorted(zip(x,y),key=lambda p:(-p[1]//2000,p[0]))
        def s(d): v=np.array([q[0] for q in d.sample(xy)],float); v[v==d.nodata]=np.nan; return v
        t=pd.DataFrame(dict(x=[p[0] for p in xy],y=[p[1] for p in xy],enc=s(E),eh=s(H),bt=s(B),mllw=s(M)))
    pt=gpd.GeoDataFrame(t.loc[t.eh.notna()|t.bt.notna()],geometry=gpd.points_from_xy(t.x[t.eh.notna()|t.bt.notna()],t.y[t.eh.notna()|t.bt.notna()]),crs=32618)
    j=gpd.sjoin(pt,g,predicate="within"); j["ko"]=(j.kind=="DRGARE").astype(int); j=j.sort_values(["band","ko"]).groupby(level=0).tail(1)
    j=j[abs((j.mllw-j.DRVAL1)-j.enc)<.15]; print("points with chart + survey",len(j)); j["mid"]=j.mllw-(j.DRVAL1+j.DRVAL2)/2
    for nm,c in (("BlueTopo dated survey","bt"),("eHydro","eh")):
        q=j[j[c].notna()&(j.kind=="DEPARE")]; q=q[q.DRVAL2.notna()&(q.DRVAL2>q.DRVAL1)]
        print(f"\n{nm}, DEPARE: rule error = chart bed - survey (+ = model too shallow)"); r=[]
        for (a,b),w in q.groupby(["DRVAL1","DRVAL2"]):
            if len(w)>=60: r.append((a,b,len(w),(w.enc-w[c]).median(),(w.enc-w[c]).quantile(.1),(w.enc-w[c]).quantile(.9),(w.mid-w[c]).median()))
        print(pd.DataFrame(r,columns="DRVAL1 DRVAL2 n rule_err p10 p90 midpoint_err".split()).sort_values("n",ascending=False).head(12).round(2).to_string(index=False)); s6=q[(q.DRVAL1<=6)]
        print("  all, DRVAL1<=6 m: n",len(s6),"rule median err %+.2f RMSE %.2f | midpoint %+.2f RMSE %.2f"%((s6.enc-s6[c]).median(),((s6.enc-s6[c])**2).mean()**.5,(s6.mid-s6[c]).median(),((s6.mid-s6[c])**2).mean()**.5))
    q=j[(j.kind=="DRGARE")&j.eh.notna()]; print("\nDRGARE vs eHydro n",len(q),"median err %+.2f"%(q.enc-q.eh).median())
