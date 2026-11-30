"""DESIGN overlay (not registered, not built into any subgrid): the upper Raritan's charted channel. Apply LOWER-ONLY, LAST:
`--overlay <key>:min` (scripts/rebuild_subgrid.py), like raritan_mouth_fix_v4 / hackensack_drgare1971_v1.

    python -I logs/raritan_tide_2026-11-27/s5_build_overlay.py     (after s1-s3)

Writes overlay/raritan_upper_channel_v1.tif (central) and overlay/raritan_upper_channel_silted_v1.tif (floors +1.0 m),
EPSG:32618, 4 m, float32, nodata -9999, m NAVD88, + overlay/PROVENANCE.txt.
  Part 1  NOAA ENC US5NYCAB (ed. 6, issued 2026-06-26) DRGARE polygons, painted at MLLW - DRVAL1 (VDatum MLLW of the nearest
          chain thalweg face, s2):  Crab Island Reach 3.8 m (1988-09), Northwest Reach 3.9 m (1962-07), Raritan River 3.0 m
          (1956-07, "depth for width of 12-30 m"). Chart 12332; CATZOC D.  lon -74.3295 .. -74.400.
  Part 2  lon -74.400 -> New Brunswick (chain s 18.3 -> 23.0 km): no chart. A 40 m slot centred on the NHD flowline at the
          H05647 (1934) low decile per 250 m (running median over 3 bins), linearly joined to the chart floor at s 18.3 km.
Guards: z < -1.5 m; only inside the NHD river polygons (nhd_area_raritan_*) buffered 10 m; nothing east of lon -74.3295
(the 2026 USACE survey RR_01 reach is left as surveyed).
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import LineString, shape
from shapely.ops import substring, unary_union
from shapely.ops import transform as shp_transform

H = "/cache/home/tpj8/nj_bight_sfincs/logs/raritan_tide_2026-11-27"
RB = "/cache/home/tpj8/nj_bight_sfincs/data/elevation_v4/riverbeds"
T = Transformer.from_crs(4326, 32618, always_xy=True)
RES, ND = 4.0, -9999.0
st = pd.read_csv(f"{H}/stations.csv")
ct = pd.read_csv(f"{H}/chain_tide.csv").set_index("s")
ml = ct.vd_mllw.interpolate(limit_direction="both")
src = pd.read_csv(f"{H}/sources_250m.csv").set_index("s")
line = LineString(np.c_[st.x, st.y])
chan = unary_union([shp_transform(lambda x, y, z=None: T.transform(x, y), shape(f["geometry"]))
                    for nm in ("nhd_area_raritan_h05647.geojson", "nhd_area_raritan_above_new_brunswick.geojson")
                    for f in json.load(open(f"{RB}/{nm}"))["features"]]).buffer(10)
dr = gpd.read_file(f"{H}/enc/drgare.geojson").to_crs(32618)
dr = dr[dr.OBJNAM.isin(["Crab Island Reach", "Northwest Reach", "Raritan River"])].copy()
dr = dr.dissolve(by="OBJNAM", aggfunc="first").reset_index()
dr["s_mid"] = [line.project(g.centroid) for g in dr.geometry]
dr["mllw"] = np.interp(dr.s_mid, ml.index, ml.values)
dr["floor"] = dr.mllw - dr.DRVAL1
x0, y0, x1, y1 = unary_union(list(dr.geometry) + [substring(line, 18000, 23200).buffer(60)]).bounds
x0, y1 = np.floor(x0 / RES) * RES - 40, np.ceil(y1 / RES) * RES + 40
W, Hh = int(np.ceil((x1 - x0 + 80) / RES)), int(np.ceil((y1 - y0 + 80) / RES))
tr = from_origin(x0, y1, RES, RES)
out = np.full((Hh, W), np.nan, "f4")
for _, r in dr.iterrows():
    m = rasterize([(r.geometry, 1)], out_shape=out.shape, transform=tr, fill=0).astype(bool)
    out[m] = np.fmin(out[m], r.floor)
# part 2: slot along the centreline
p10 = src.h05647_p10.loc[20000:24000].rolling(3, center=True, min_periods=1).median()
s_end_chart = 18300.0
z_chart_end = float(dr.loc[dr.OBJNAM == "Raritan River", "floor"].iloc[0])
ss = np.arange(s_end_chart, 23000.0 + 1, 50.0)
zz = np.where(ss < p10.index.min(), np.interp(ss, [s_end_chart, p10.index.min()], [z_chart_end, p10.iloc[0]]),
              np.interp(ss, p10.index, p10.values))
for s_, z_ in zip(ss, zz):
    seg = substring(line, s_, s_ + 50.0).buffer(20.0, cap_style=2)
    m = rasterize([(seg, 1)], out_shape=out.shape, transform=tr, fill=0).astype(bool)
    out[m] = np.fmin(out[m], z_)
inside = rasterize([(chan, 1)], out_shape=out.shape, transform=tr, fill=0).astype(bool)
xs = x0 + (np.arange(W) + 0.5) * RES
lon_edge_x = T.transform(-74.3295, 40.49)[0]
out[~inside] = np.nan
out[:, xs > lon_edge_x] = np.nan
out[out >= -1.5] = np.nan
import os  # noqa: E402

os.makedirs(f"{H}/overlay", exist_ok=True)
for nm, add in (("raritan_upper_channel_v1", 0.0), ("raritan_upper_channel_silted_v1", 1.0)):
    a = np.where(np.isfinite(out), np.minimum(out + add, -1.5), ND).astype("f4")
    a[~np.isfinite(out)] = ND
    with rasterio.open(f"{H}/overlay/{nm}.tif", "w", driver="GTiff", height=Hh, width=W, count=1, dtype="float32",
                       crs="EPSG:32618", transform=tr, nodata=ND, compress="deflate", tiled=True) as d:
        d.write(a, 1)
    v = a[a != ND]
    print(nm, f"{v.size * RES * RES / 1e4:.1f} ha painted, floor p5/p50/p95 {np.percentile(v, 5):.2f}/{np.median(v):.2f}/"
          f"{np.percentile(v, 95):.2f} m NAVD88")
print(dr[["OBJNAM", "DRVAL1", "SORDAT", "mllw", "floor", "s_mid"]].round(2).to_string())
print("part 2 floor profile (s, z):", [(int(a), round(float(b), 2)) for a, b in zip(ss[::10], zz[::10])])
