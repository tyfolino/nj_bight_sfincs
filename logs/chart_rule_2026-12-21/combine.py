"""The chart tier is lower-only ON the DEM. Held-out surveys vs the COMBINED bed at points where a survey exists (survey withheld): DEM alone; min(DEM, old chart); min(DEM, new chart); and
T = the new chart depth ONLY where the DEM stands above the chart's shallow limit (the DEM contradicts the chart), else the DEM; TL = T, but never above the DEM."""
import importlib.util, os, sys, numpy as np, pandas as pd, geopandas as gpd, shapely, rasterio
sys.path.insert(0,os.getcwd()); sp=importlib.util.spec_from_file_location("build_bed_rules","scripts/build_bed_rules.py"); B=importlib.util.module_from_spec(sp); sys.modules["build_bed_rules"]=B; sp.loader.exec_module(B)
from nj_sfincs import bedrules as br
P="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/2012_chart/"; S="/scratch/tpj8/chart_rule_2026-12-21/"
def one(j):
    ix,X,Y,x0,y0=j; T=rasterio.Affine(10,0,x0,0,-10,y0+2000); z,_=B.base_on(T,(200,200),None); w=B._polys_on(B.OUT/"masks/water_all.gpkg",(200,200),T); r=np.clip(((y0+2000-Y)//10).astype(int),0,199); c=np.clip(((X-x0)//10).astype(int),0,199); return ix,z[r,c],w[r,c]
if __name__=="__main__":
    from concurrent.futures import ProcessPoolExecutor
    t=pd.read_parquet(S+"eval.parquet"); t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); t["tx"],t["ty"]=t.x//2000*2000,t.y//2000*2000
    # shallow water decides the question: keep tiles holding points with the survey above -8 m; at most 700 tiles
    t["ref"]=t.eh.fillna(t.bt); k=t[t.ref>-8].groupby(["tx","ty"]).size(); k=k[k>=5]; k=k.sample(min(700,len(k)),random_state=2).index; g0=t.set_index(["tx","ty"]).loc[k].reset_index(); g0["base"]=np.nan; g0["water"]=False
    J=[(v.index.values,v.x.values,v.y.values,a,b) for (a,b),v in g0.groupby(["tx","ty"])]
    with ProcessPoolExecutor(int(sys.argv[1])) as ex:
        for ix,z,w in ex.map(one,J,chunksize=8): g0.loc[ix,"base"]=z; g0.loc[ix,"water"]=w
    g=gpd.read_parquet(P+"r3_enc_polys.parquet"); s=pd.read_parquet(P+"r3_enc_soundings.parquet"); dr=(g.kind=="DRGARE").values; ia,ip=shapely.STRtree(shapely.points(g0.x.values,g0.y.values)).query(g.geometry.values,predicate="intersects")
    q=pd.DataFrame(dict(p=ip,a=ia,b=g.band.values[ia],d=dr[ia])).sort_values(["p","b","d"]).drop_duplicates("p",keep="last"); e=g0.loc[q.p].reset_index(drop=True); a=q.a.values
    e["d1"]=g.drval1.values[a]; e["cd"]=br.chart_depth(a,e.x.values,e.y.values,g.drval1.values,g.drval2.values,dr,s.area.values,s.x.values,s.y.values,s.depth.values); e.to_parquet(S+"combine.parquet")
    e=e[e.water.astype(bool)&e.base.notna()]; o=e.mllw-e.d1; n=e.mllw-e.cd; hit=e.base>o
    V=dict(DEM=e.base,old=np.minimum(e.base,o),new_min=np.minimum(e.base,n),T=np.where(hit,n,e.base),TL=np.where(hit,np.minimum(n,e.base),e.base)); f=lambda x:f"{np.median(x):+.2f}/{(x**2).mean()**.5:.2f}"; L=[]
    for nm,m in (("BlueTopo, survey > -6",e.eh.isna()&(e.ref>-6)),("  DEM above the shallow limit",e.eh.isna()&(e.ref>-6)&hit),("  DEM within/below the range",e.eh.isna()&(e.ref>-6)&~hit),("BlueTopo, survey < -6",e.eh.isna()&(e.ref<=-6)),("  DEM above the shallow limit",e.eh.isna()&(e.ref<=-6)&hit),("eHydro all",e.eh.notna()),("  DEM above the shallow limit",e.eh.notna()&hit),("  DEM within/below",e.eh.notna()&~hit),("mapped rivers",e.river.astype(bool)),("  DEM above the shallow limit",e.river.astype(bool)&hit),("  DEM within/below",e.river.astype(bool)&~hit)):
        L.append((nm,int(m.sum()),*[f((np.asarray(v)-e.ref.values)[m.values]) if m.sum()>5 else "" for v in V.values()]))
    print(len(J),"tiles; bed minus survey, median/RMSE, + = too shallow"); print(pd.DataFrame(L,columns=["set","n",*V]).to_string(index=False))
