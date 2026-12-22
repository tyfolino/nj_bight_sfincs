"""The production function (bedrules.chart_depth) against the held-out surveys, finest chart per point."""
import sys, numpy as np, pandas as pd, geopandas as gpd, shapely; sys.path.insert(0,"."); from nj_sfincs import bedrules as br
P="/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/2012_chart/"; g=gpd.read_parquet(P+"r3_enc_polys.parquet"); s=pd.read_parquet(P+"r3_enc_soundings.parquet"); assert (g.area_no==np.arange(len(g))).all()
t=pd.read_parquet("/scratch/tpj8/chart_rule_2026-12-21/eval.parquet"); t=t[t.eh.notna()|t.bt.notna()].reset_index(drop=True); ia,ip=shapely.STRtree(shapely.points(t.x.values,t.y.values)).query(g.geometry.values,predicate="intersects"); dr=(g.kind=="DRGARE").values
q=pd.DataFrame(dict(p=ip,a=ia,b=g.band.values[ia],d=dr[ia])).sort_values(["p","b","d"]).drop_duplicates("p",keep="last"); t=t.loc[q.p].reset_index(drop=True); a=q.a.values
new=t.mllw.values-br.chart_depth(a,t.x.values,t.y.values,g.drval1.values,g.drval2.values,dr,s.area.values,s.x.values,s.y.values,s.depth.values); old=t.mllw.values-g.drval1.values[a]
for src in ("bt","eh"):
    ref=t[src].values if src=="eh" else np.where(t.eh.notna(),np.nan,t.bt); 
    for nm,m in (("survey above -6 m",ref>-6),("survey below -6 m",ref<=-6),("mapped rivers",t[[c for c in t.columns if "riv" in c][0]].values.astype(bool)),("dredged areas",dr[a])):
        m=m&np.isfinite(ref); eo,en=(old-ref)[m],(new-ref)[m]
        if m.sum()>20: print(f"{dict(bt='BlueTopo',eh='eHydro')[src]:9s}{nm:20s} n {m.sum():6d}  old {np.median(eo):+.2f}/{(eo**2).mean()**.5:.2f}  new {np.median(en):+.2f}/{(en**2).mean()**.5:.2f}  new > 3 m too deep {(en<-3).mean():.1%}")
