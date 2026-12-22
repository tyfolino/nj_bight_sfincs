"""Score candidate chart-depth rules against held-out surveys (eHydro, dated BlueTopo; the surveys are never given to a candidate).
A = DRVAL1 (current) ; B = midpoint, half-range capped ; C = TIN through SOUNDG + DEPCNT, clipped to the area's range ;
D = C, but B where the area holds no sounding ; E = median sounding of the area, else B ; G = BlueTopo's own 'NBS Generalization' fill (scored vs eHydro only)."""
import glob, os, sys, time, numpy as np, pandas as pd, geopandas as gpd, pyogrio, rasterio, shapely
from concurrent.futures import ProcessPoolExecutor
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import cKDTree
os.environ["OGR_S57_OPTIONS"]="SPLIT_MULTIPOINT=ON,ADD_SOUNDG_DEPTH=ON,RETURN_PRIMITIVES=OFF,UPDATES=APPLY,LNAM_REFS=OFF"
O="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r"; P=O+"/products/2012/"; S="/scratch/tpj8/chart_rule_2026-12-21/"; BB=(-75.9,38.5,-73.4,41.3); CAP=3.0
t0=time.time(); say=lambda *a: print(f"[{time.time()-t0:4.0f}s]",*a,file=sys.stderr,flush=True)
def cell(f):
    b=int(os.path.basename(f)[2]); A=[];Q=[];C=[]
    for l in ("DEPARE","DRGARE"):
        try: v=pyogrio.read_dataframe(f,layer=l,bbox=BB,columns=["DRVAL1","DRVAL2"])
        except Exception: continue
        v=v[v.geom_type.isin(["Polygon","MultiPolygon"])]
        if len(v): A.append(v.assign(kind=l,band=b))
    try:
        v=pyogrio.read_dataframe(f,layer="SOUNDG",bbox=BB,columns=["DEPTH"]); Q.append(pd.DataFrame(dict(x=v.geometry.x,y=v.geometry.y,d=v.DEPTH.astype(float),band=b)))
    except Exception: pass
    try:
        v=pyogrio.read_dataframe(f,layer="DEPCNT",bbox=BB,columns=["VALDCO"]); v=v[v.VALDCO.notna()]; c,i=shapely.get_coordinates(v.geometry.values,return_index=True); C.append(pd.DataFrame(dict(x=c[:,0],y=c[:,1],d=v.VALDCO.astype(float).values[i],band=b)))
    except Exception: pass
    return A,Q,C
def thin(p):
    """contours: one vertex per 20 m cell and chart band"""
    c=(p.k=="c").values; key=pd.Series(list(zip((p.x[c]//20).astype(int),(p.y[c]//20).astype(int),p.band[c])),index=p.index[c]); return p.drop(key.index[key.duplicated()])
def load():
    fs={os.path.basename(f):f for f in sorted(glob.glob(O+"/raw/enc/extracted/**/*.000",recursive=True))}
    with ProcessPoolExecutor(12) as ex: R=list(ex.map(cell,fs.values(),chunksize=4))
    g=gpd.GeoDataFrame(pd.concat([a for r in R for a in r[0]],ignore_index=True),crs=4326).to_crs(32618)
    for c in ("DRVAL1","DRVAL2"): g[c]=pd.to_numeric(g[c],errors="coerce")
    g=g[g.DRVAL1.notna()].reset_index(drop=True); pt=pd.concat([q for r in R for q in r[1]],ignore_index=True).assign(k="s"); ct=pd.concat([q for r in R for q in r[2]],ignore_index=True).assign(k="c"); p=pd.concat([pt,ct],ignore_index=True)
    q=gpd.GeoSeries(gpd.points_from_xy(p.x,p.y),crs=4326).to_crs(32618); p["x"],p["y"]=q.x,q.y; return g,thin(p[p.d.notna()]).drop_duplicates(["x","y","k"]).reset_index(drop=True)
def inside(geoms,x,y):
    """(polygon index, point index) pairs; the POLYGON is the query geometry, so shapely prepares it once"""
    return shapely.STRtree(shapely.points(x,y)).query(geoms,predicate="intersects")
def finest(g,x,y):
    """index of the largest-scale chart polygon at each point (DRGARE over DEPARE within a band), -1 = none"""
    j,i=inside(g.geometry.values,x,y); r=(g.band.values*2+(g.kind.values=="DRGARE"))[j]; o=np.lexsort((r,i)); out=np.full(len(x),-1); out[i[o]]=j[o]; return out
if __name__=="__main__":
    g,p=load(); say(len(g),"areas",(p.k=="s").sum(),"soundings",(p.k=="c").sum(),"contour vertices")
    a=finest(g,p.x.values,p.y.values); p["area"]=a; p=p[(a>=0)]; p=p[p.band.values==g.band.values[p.area.values]]; say("on the finest chart",(p.k=="s").sum(),(p.k=="c").sum())
    ct=p[p.k=="c"]; ct=ct[~pd.Series(list(zip((ct.x//20).astype(int),(ct.y//20).astype(int))),index=ct.index).duplicated()]; so=p[p.k=="s"]; use=pd.concat([so,ct])
    g["nsnd"]=so.groupby("area").size().reindex(g.index).fillna(0); g["med"]=so.groupby("area").d.median().reindex(g.index)
    hi=g.DRVAL2.where(g.DRVAL2>g.DRVAL1,g.DRVAL1); g["B"]=g.DRVAL1+np.minimum((hi-g.DRVAL1)/2,CAP/1.0); g["hi"]=hi; g["E"]=g.med.where(g.nsnd>0,g.B)
    g.to_parquet(S+"areas.parquet"); so.to_parquet(S+"soundings.parquet"); use[["x","y","d","k"]].to_parquet(S+"tinpts.parquet")
    rng=np.random.default_rng(3)
    with rasterio.open(P+"r3_enc.tif") as E: f=8; e=E.read(1,out_shape=(E.height//f,E.width//f)); T=E.transform*rasterio.Affine.scale(E.width/(E.width//f),E.height/(E.height//f)); ok=np.argwhere((e!=E.nodata)&np.isfinite(e)); k=ok[rng.choice(len(ok),min(200000,len(ok)),replace=False)]
    x,y=T*(k[:,1]+.5,k[:,0]+.5); o=np.lexsort((x,-(y//2000))); xy=list(zip(x[o],y[o]))
    def s(f):
        with rasterio.open(f) as d: v=np.array([q[0] for q in d.sample(xy)],float); v[v==d.nodata]=np.nan; return v
    t=pd.DataFrame(dict(x=x[o],y=y[o],eh=s(P+"r3_ehydro.tif"),bt=s(P+"r3_bluetopo.vrt"),mllw=s(O+"/datums/mllw_navd88_nj3r.tif"),enc=s(P+"r3_enc.tif"))); say("sampled",len(t))
    t["area"]=finest(g,t.x.values,t.y.values); t=t[(t.area>=0)&t.mllw.notna()].reset_index(drop=True); q=g.loc[t.area].reset_index(drop=True)
    F=LinearNDInterpolator(use[["x","y"]].values,use.d.values); tin=F(t.x.values,t.y.values); say("TIN",len(use)); tin=np.clip(np.where(np.isfinite(tin),tin,q.B),q.DRVAL1,q.hi)
    t["A"]=q.DRVAL1; t["B"]=q.B; t["C"]=tin; t["D"]=np.where((q.nsnd>0)|(q.kind=="DRGARE"),tin,q.B); t["E"]=np.where(q.kind=="DRGARE",q.DRVAL1,q.E); t["kind"],t["d1"],t["hi"],t["nsnd"]=q.kind,q.DRVAL1,q.hi,q.nsnd
    st=gpd.read_file(O+"/masks/stream.gpkg",columns=[]).to_crs(32618) if os.path.exists(O+"/masks/stream.gpkg") else None
    t["river"]=False
    if st is not None: _,i=inside(st.geometry.values,t.x.values,t.y.values); t.loc[np.unique(i),"river"]=True
    t.to_parquet(S+"eval.parquet"); say("eval written; river pts",int(t.river.sum()))
    def table(w,ref,nm):
        r=[]
        for c in "ABCDE":
            z=t.loc[w.index,"mllw"]-w[c]; er=z-w[ref]; tile=er.groupby([w.x//2000,w.y//2000]).median(); r.append((c,len(w),er.median(),er.abs().median(),(er**2).mean()**.5,len(tile),tile.median(),(tile**2).mean()**.5))
        print("\n"+nm); print(pd.DataFrame(r,columns="rule n med_err med_abs rmse tiles2km tile_med tile_rmse".split()).round(2).to_string(index=False))
    sh=(t.kind=="DEPARE")&(t.d1<=6)
    table(t[sh&t.bt.notna()],"bt","SHALLOW depth areas (DRVAL1 <= 6 m) vs dated BlueTopo surveys, + = model too shallow")
    table(t[sh&t.eh.notna()],"eh","SHALLOW depth areas vs eHydro"); table(t[sh&t.river&t.bt.notna()],"bt","... RIVERS only vs BlueTopo"); table(t[sh&t.river&t.eh.notna()],"eh","... RIVERS only vs eHydro")
    table(t[(t.kind=="DEPARE")&(t.d1>6)&t.bt.notna()],"bt","DEEP areas (DRVAL1 > 6 m) vs BlueTopo")
    w=t[sh&t.bt.notna()]; print("\nshare of areas' points with a sounding in the area:",round((w.nsnd>0).mean(),2),"| rivers",round((w[w.river].nsnd>0).mean(),2)); table(w[w.nsnd==0],"bt","areas WITHOUT soundings"); say("done")
