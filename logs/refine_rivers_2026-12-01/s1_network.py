#!/usr/bin/env python
"""Step 1: merge the NHDPlus HR tiles, clip to the nj2 ring, snap each of the 61 nj2 river
sources to its flowline and trace downstream (DnHydroSeq) to the ring's water.
Writes /scratch/tpj8/nhdplus_hr/work/{flowlines_nj2.parquet, inflow_paths.parquet}."""
import json
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, shapely, shapely.ops, xarray as xr

ROOT = Path(__file__).resolve().parents[2]
W = Path("/scratch/tpj8/nhdplus_hr/work")
CRS = 32618
parts = []
for f in sorted(Path("/scratch/tpj8/nhdplus_hr/tiles").glob("fl_*.geojson")):
    g = gpd.read_file(f)
    if len(g):
        parts.append(g)
fl = pd.concat(parts, ignore_index=True).drop_duplicates("nhdplusid")
fl = gpd.GeoDataFrame(fl, geometry="geometry", crs=4326).to_crs(CRS)
ring = gpd.read_file(ROOT / "data" / "region_nj2.geojson").to_crs(CRS).union_all()
fl = fl[fl.intersects(ring)].copy()
fl["geometry"] = fl.geometry.intersection(ring)
fl = fl[~fl.geometry.is_empty]
for c in ("hydroseq", "dnhydroseq", "levelpathi", "nhdplusid"):
    fl[c] = fl[c].astype("int64")
print(len(fl), "flowlines in ring, km", fl.length.sum() / 1e3)
fl.to_parquet(W / "flowlines_nj2.parquet")

# sources
d = xr.open_dataset(ROOT / "data/nj2_design/discharge/usgs_sandy_discharge_nj2_iv.nc")
src = pd.DataFrame({"site": [f"{int(i):08d}" for i in d["index"].values], "lon": d.lon.values,
                    "lat": d.lat.values, "qmax": d.discharge.max("time").values,
                    "area_scale": d.area_scale.values})
import importlib.util, sys
spec = importlib.util.spec_from_file_location("dl", ROOT / "scripts/download_usgs_sandy_discharge.py")
sys.path.insert(0, str(ROOT))
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)
meta = pd.DataFrame(dl.STATIONS_V4).set_index("id")
src = src.join(meta[["river", "da_mi2", "side"]], on="site")
src["da_km2_scaled"] = src.da_mi2 * 2.58999 * src.area_scale
sg = gpd.GeoDataFrame(src, geometry=gpd.points_from_xy(src.lon, src.lat), crs=4326).to_crs(CRS)

by_hs = fl.set_index("hydroseq")
rows, paths = [], []
for i, s in sg.iterrows():
    cand = fl[fl.distance(s.geometry) < 300].copy()
    if not len(cand):
        rows.append({**s.drop("geometry"), "snap_m": np.nan}); continue
    cand["d"] = cand.distance(s.geometry)
    # prefer the line whose DA is closest (log) to the gauge's scaled DA, within 300 m
    cand["score"] = cand.d / 50 + np.abs(np.log(cand.totdasqkm / s.da_km2_scaled))
    ok = np.abs(np.log(cand.totdasqkm / s.da_km2_scaled)) < np.log(3)
    if ok.any() and not ok.all():  # a line with a DA near the gauge's beats a nearer main stem
        cand = cand[ok]
    c = cand.sort_values("score").iloc[0]
    # walk downstream
    hs, seq, k = int(c.hydroseq), [], 0
    start_frac = c.geometry.project(s.geometry)
    while hs in by_hs.index and k < 2000:
        r = by_hs.loc[hs]
        if isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        seq.append(r); hs = int(r.dnhydroseq); k += 1
    seg = gpd.GeoDataFrame(seq, crs=CRS)
    seg["site"] = s.site; seg["river"] = s.river; seg["order"] = range(len(seg))
    # cut the first line at the source point
    g0 = seg.geometry.iloc[0]
    if g0.geom_type == "LineString":
        seg.iloc[0, seg.columns.get_loc("geometry")] = shapely.ops.substring(g0, start_frac, g0.length)
    paths.append(seg)
    rows.append({**s.drop("geometry"), "snap_m": c.d, "snap_da": c.totdasqkm,
                 "snap_name": c.gnis_name, "path_km": seg.length.sum() / 1e3, "n_seg": len(seg)})
import shapely.ops  # noqa
out = pd.DataFrame(rows)
print(out[["site", "river", "qmax", "da_km2_scaled", "snap_m", "snap_da", "snap_name", "path_km"]].to_string())
pd.concat(paths, ignore_index=True).to_parquet(W / "inflow_paths.parquet")
out.to_csv(Path(__file__).parent / "sources_snap.csv", index=False)
