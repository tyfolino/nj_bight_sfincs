"""Which BlueTopo pixels in the v4 ring come from a survey NEWER than the CUDEM 1/9" tile under them?

    python -I logs/modern_inputs_2026-11-04/bluetopo_newer.py [--workers 16]

User decision 11-04 (3): BlueTopo only where its survey is newer than CUDEM's.
Decision 11-03 (v2 prefreeze #2): contributor 0 ("NBSGeneralization") stays OUT.

NEWER is decided against the CUDEM tile BUILD under the pixel, by the newest source date that
build could contain (cudem_survey_dates.md, logs/modern_bed_2026-10-28/):
    2014v1  2013-01-01  (Sandy 1/9" ISO lineage, temporal extent 1930 -> 2013-01-01)
    2015v1  2015-01-01  (no document; ASSUMED: the Sandy rules with a 2014 cut-off)
    2016v1  2016-01-01  (ASSUMED; outside the v4 ring in practice)
    2018v2  2018-01-01  (NJ 2018 report Table 1: NOS to 2015, USACE 2015-17)
    2019v1  2019-01-01  (Chesapeake 2019 report: NOS to 2017, USACE 2011-18)
    none    2013-01-01  (no 1/9" tile: CUDEM 1/3" 2014v1 or GMRT below; 1/3" cut-off used)
A survey whose END date is after the cut-off cannot be inside that build: a SUFFICIENT test,
conservative by construction (a survey just before a cut-off that CUDEM did not use is missed).

Classes (uint8) of the 16 m mask, inside the ring only:
    1 newer, named survey, BlueTopo z < -1 m          <- the proposed tier
    2 newer, named survey, z >= -1 m (topobathy lidar / intertidal; left to modern_land)
    3 named survey, NOT newer than the CUDEM build under it
    4 contributor 0 / NBSGeneralization (out, decision 11-03)
    0 outside the ring or no BlueTopo
Outputs (this dir): bluetopo_tiles.csv, bluetopo_surveys.csv, bluetopo_newer_summary.txt,
bluetopo_newer.png; rasters on scratch: derived/bluetopo_class_16m.tif, bluetopo_z_16m.tif.
"""
import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj  # noqa: F401
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from shapely.geometry import box

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
HERE = REPO / "logs/modern_inputs_2026-11-04"
M26 = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026")
RAW = M26 / "raw/bluetopo"
DER = M26 / "derived"
RES = 16.0
CUT = {"2014v1": "2013-01-01", "2015v1": "2015-01-01", "2016v1": "2016-01-01",
       "2018v2": "2018-01-01", "2019v1": "2019-01-01"}
NONE_CUT = "2013-01-01"
VCODE = {v: i + 1 for i, v in enumerate(sorted(CUT))}  # 0 = no 1/9" tile


def cudem_tiles():
    """{(north, west): version} from the two VRTs the bed reads (same tile -> same version)."""
    out = {}
    for vrt in (REPO / "data/elevation_v3/cudem_nj_v3.vrt", REPO / "data/elevation_v4/cudem_delaware_v4.vrt"):
        for m in re.finditer(r"ncei19_n(\d+)x(\d+)_w(\d+)x(\d+)_(\d{4}v\d)\.tif", vrt.read_text()):
            n = int(m[1]) + int(m[2]) / 100
            w = -(int(m[3]) + int(m[4]) / 100)
            v = m[5]
            if out.get((n, w), v) != v:
                raise SystemExit(f"tile {n},{w} has two versions {out[(n, w)]} {v}")
            out[(n, w)] = v
    return out


def rat(aux):
    r = ET.parse(aux).getroot()
    b = [x for x in r.iter("PAMRasterBand") if x.get("band") == "3"][0]
    t = b.find("GDALRasterAttributeTable")
    names = [f.find("Name").text for f in t.findall("FieldDefn")]
    rows = [dict(zip(names, [f.text for f in row.findall("F")])) for row in t.findall("Row")]
    d = pd.DataFrame(rows)
    d["value"] = d["value"].astype(int)
    return d


def work(args):
    tif, ring_utm, cud, grid = args
    tile = Path(tif).name.split("_")[1]
    with rasterio.open(tif) as src:
        z = src.read(1, masked=True)
        c = src.read(3)
        tr, shp, crs = src.transform, (src.height, src.width), src.crs
        res = src.res[0]
    if crs.to_epsg() not in (26918, None) and "UTM zone 18N" not in crs.to_wkt():
        return dict(tile=tile, err=f"crs {crs}")
    valid = ~np.ma.getmaskarray(z)
    zz = np.where(valid, z.filled(np.nan), np.nan).astype("float32")
    inring = rasterize([(ring_utm, 1)], out_shape=shp, transform=tr, fill=0, dtype="uint8").astype(bool)
    vcode = rasterize(cud, out_shape=shp, transform=tr, fill=0, dtype="uint8")
    t = rat(tif + ".aux.xml")
    t["named"] = (t.value != 0) & ~t.source_survey_id.fillna("").str.contains("Generaliz", case=False)
    lut_end = dict(zip(t.value, t.survey_date_end.fillna("0000-00-00")))
    # per-pixel newer test, done per (contributor, cudem version) pair
    vals, inv = np.unique(c, return_inverse=True)
    inv = inv.reshape(c.shape)
    named = np.isin(c, t.value[t.named].values)
    cutv = {0: NONE_CUT, **{VCODE[k]: v for k, v in CUT.items()}}
    newer = np.zeros(shp, bool)
    for vc, cut in cutv.items():
        sel_vals = [v for v in vals if lut_end.get(v, "0000") > cut]
        if sel_vals:
            newer |= (vcode == vc) & np.isin(c, sel_vals)
    m = valid & inring
    cls = np.zeros(shp, "uint8")
    cls[m & named & newer & (zz < -1)] = 1
    cls[m & named & newer & ~(zz < -1)] = 2
    cls[m & named & ~newer] = 3
    cls[m & ~named] = 4
    a = res * res / 1e6
    rec = dict(tile=tile, res=res, file=Path(tif).name,
               km2_ring=m.sum() * a, km2_c1=(cls == 1).sum() * a, km2_c2=(cls == 2).sum() * a,
               km2_c3=(cls == 3).sum() * a, km2_c4=(cls == 4).sum() * a)
    # per survey rows (class 1 + 2 only), with the CUDEM build they beat
    sv = []
    for cl in (1, 2):
        mm = cls == cl
        if not mm.any():
            continue
        df = pd.DataFrame(dict(v=c[mm], vc=vcode[mm], z=zz[mm]))
        for (v, vc), g in df.groupby(["v", "vc"]):
            sv.append(dict(value=int(v), vc=int(vc), cls=cl, n=len(g), km2=len(g) * a,
                           z_p50=float(np.median(g.z)), tile=tile))
    sv = pd.DataFrame(sv)
    if len(sv):
        sv = sv.merge(t[["value", "source_survey_id", "source_institution", "survey_date_start",
                         "survey_date_end", "coverage", "bathy_coverage"]], on="value", how="left")
    # project class + z onto the 16 m mosaic (nearest), only the window this tile touches
    gt, (H, W) = grid
    l, b_, r_, t_ = rasterio.transform.array_bounds(*shp, tr)
    c0 = max(int((l - gt.c) // RES), 0); c1 = min(int(np.ceil((r_ - gt.c) / RES)), W)
    r0 = max(int((gt.f - t_) // RES), 0); r1 = min(int(np.ceil((gt.f - b_) / RES)), H)
    if c1 <= c0 or r1 <= r0:
        return rec, sv, None
    wt = gt * rasterio.Affine.translation(c0, r0)
    oc = np.zeros((r1 - r0, c1 - c0), "uint8")
    oz = np.full((r1 - r0, c1 - c0), np.nan, "float32")
    reproject(cls, oc, src_transform=tr, src_crs=crs, dst_transform=wt, dst_crs=crs,
              resampling=Resampling.nearest, src_nodata=0, dst_nodata=0)
    reproject(zz, oz, src_transform=tr, src_crs=crs, dst_transform=wt, dst_crs=crs,
              resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    return rec, sv, (r0, c0, oc, oz)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    ring = gpd.read_file(REPO / "data/region_v4.geojson").to_crs(32618)
    ring_utm = ring.union_all()
    xmin, ymin, xmax, ymax = ring_utm.bounds
    gt = from_origin(np.floor(xmin / RES) * RES, np.ceil(ymax / RES) * RES, RES, RES)
    W = int(np.ceil((xmax - gt.c) / RES)); H = int(np.ceil((gt.f - ymin) / RES))
    tiles = cudem_tiles()
    cg = gpd.GeoDataFrame(dict(code=[VCODE[v] for v in tiles.values()]),
                          geometry=[box(w, n - 0.25, w + 0.25, n).segmentize(0.005) for (n, w) in tiles],
                          crs=4326).to_crs(32618)
    cud = list(zip(cg.geometry, cg.code))
    tifs = sorted(glob.glob(str(RAW / "BlueTopo_*.tiff")))
    print(f"{len(tifs)} tiles; mosaic {W} x {H} at {RES} m; {len(tiles)} CUDEM 1/9 tiles", flush=True)
    C = np.zeros((H, W), "uint8"); Z = np.full((H, W), np.nan, "float32")
    recs, svs = [], []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, out in enumerate(ex.map(work, [(t, ring_utm, cud, (gt, (H, W))) for t in tifs], chunksize=2)):
            if isinstance(out, dict):
                print("ERR", out); continue
            rec, sv, win = out
            recs.append(rec); svs.append(sv)
            if win is not None:
                r0, c0, oc, oz = win
                h, w = oc.shape
                sub = C[r0:r0 + h, c0:c0 + w]
                put = (oc > 0) & ((sub == 0) | (oc < sub))  # overlap: the finer/better class wins
                sub[put] = oc[put]
                Z[r0:r0 + h, c0:c0 + w][put] = oz[put]
            if i % 25 == 0:
                print(f"  {i}/{len(tifs)}", flush=True)
    T = pd.DataFrame(recs).sort_values("km2_c1", ascending=False)
    T.to_csv(HERE / "bluetopo_tiles.csv", index=False, float_format="%.4f")
    S = pd.concat([s for s in svs if len(s)], ignore_index=True)
    inv = {v: k for k, v in VCODE.items()}
    S["cudem_build"] = S.vc.map(lambda v: inv.get(v, "none(1/3in 2014v1 or GMRT)"))
    S.to_csv(HERE / "bluetopo_surveys_by_tile.csv", index=False, float_format="%.4f")
    g = (S.groupby(["source_survey_id", "source_institution", "survey_date_start", "survey_date_end", "cls"])
          .agg(km2=("km2", "sum"), z_p50=("z_p50", "median"),
               cudem_builds=("cudem_build", lambda x: "|".join(sorted(set(x)))),
               tiles=("tile", lambda x: len(set(x))))
          .reset_index().sort_values(["cls", "km2"], ascending=[True, False]))
    g.to_csv(HERE / "bluetopo_surveys.csv", index=False, float_format="%.4f")
    prof = dict(driver="GTiff", height=H, width=W, count=1, crs="EPSG:32618", transform=gt,
                compress="deflate", tiled=True, blockxsize=512, blockysize=512)
    for name, arr, dt, nd in (("bluetopo_class_16m.tif", C, "uint8", 0), ("bluetopo_z_16m.tif", Z, "float32", np.nan)):
        tmp = DER / (name + ".tmp")
        with rasterio.open(tmp, "w", dtype=dt, nodata=nd, **prof) as d:
            d.write(arr, 1)
            d.update_tags(SCRIPT=str(Path(__file__).relative_to(REPO)),
                          CLASSES="1 newer z<-1 | 2 newer z>=-1 | 3 not newer | 4 contributor 0")
        os.replace(tmp, DER / name)
    print(T[["km2_ring", "km2_c1", "km2_c2", "km2_c3", "km2_c4"]].sum().round(2).to_string())
    print("16 m mosaic km2 by class:", {k: round(float((C == k).sum() * RES * RES / 1e6), 2) for k in range(1, 5)})


if __name__ == "__main__":
    main()
