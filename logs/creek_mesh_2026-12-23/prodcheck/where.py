import nj_sfincs  # noqa: F401
import geopandas as gpd, numpy as np, shapely
W = "/scratch/tpj8/grid_rules_2026-12-20_rulebed/rivers_work/"
n = gpd.read_file("logs/creek_mesh_2026-12-23/prodcheck/step1d/rivers/narrow_channels_rule.geojson")
t = gpd.read_file("/scratch/tpj8/engine_gate/creek_mesh_2026-12-23/refinement_creek.geojson"); o = t[t.name.str.startswith("narrow_channels")]
def only(p, q):  # rows with an exact twin on the other side drop out first
    k = {shapely.normalize(g).wkb for g in q.geometry}; r = [g for g in p.geometry if shapely.normalize(g).wkb not in k]; return r
a, b = only(n, o), only(o, n); print("rows without an exact twin:", len(a), len(b))
A, B = shapely.union_all(a), shapely.union_all(b)
fl = gpd.read_parquet(W + "fl.parquet", columns=["FType", "GNIS_Name", "geometry"]); fl = fl[(fl.FType == 558) & fl.GNIS_Name.notna()].reset_index(drop=True)
E = shapely.union_all(gpd.read_parquet(W + "area_mask.parquet").geometry.values).boundary
for lab, d in (("only in production", A.difference(B)), ("only in tested mesh", B.difference(A))):
    s = gpd.GeoSeries([d], crs=32618).explode(index_parts=False).reset_index(drop=True); s = s[s.area > 100]; c = s.centroid; ll = c.to_crs(4326)
    for k in s.index: print(f"{lab}: {s[k].area:8,.0f} m2 at {ll[k].y:.4f}, {ll[k].x:.4f} {fl.GNIS_Name.iloc[fl.sindex.nearest(c[k])[1][0]]}; {E.distance(c[k]):,.0f} m from the area's edge")
