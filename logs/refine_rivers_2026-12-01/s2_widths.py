#!/usr/bin/env python
"""Step 2: sample every NHDPlus HR network flowline in the nj2 ring every 12.5 m and give each
sample a channel WIDTH and the flags the rule selects on.
  width: inside an NHD StreamRiver / CanalDitch AREA -> 2 x distance to its bank (v4's
         narrow-channel method); inside a Lake / Reservoir / Estuary waterbody -> open water
         (inf); else Bieger et al. 2015 regional bankfull curve on TotDASqKm
         (Atlantic Plain 2.22 DA^0.363, Appalachian Highlands 3.12 DA^0.415, m / km2),
         side of a hand-drawn fall line.
  flags: inflow (on a path traced downstream from one of the 61 nj2 sources), motf (inside
         Sandy's MOTF extent), bed (coarse 25 m bed, min of 3 x 3 samples at 12.5 m), the
         frozen mesh's current cell size there.
Writes /scratch/tpj8/nhdplus_hr/work/samples.parquet."""
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, rasterio, shapely
import sys
sys.path.insert(0, str(Path(__file__).parent))
from qtcount import QT

ROOT = Path(__file__).resolve().parents[2]
W = Path("/scratch/tpj8/nhdplus_hr/work"); TILES = Path("/scratch/tpj8/nhdplus_hr/tiles")
CRS = 32618; STEP = 12.5

#: Fall line (Atlantic Plain | Piedmont / New England, Fenneman 1946), straight lines between
#: named points; the polygon is the Appalachian-Highlands side (N / W).
FALL_LINE = (("newark_de", -75.75, 39.68), ("wilmington", -75.56, 39.75), ("chester", -75.36, 39.86),
             ("fairmount", -75.18, 39.97), ("morrisville", -74.85, 40.19), ("trenton", -74.76, 40.22),
             ("princeton_jct", -74.60, 40.33), ("new_brunswick", -74.45, 40.49),
             ("perth_amboy", -74.30, 40.53), ("staten_is", -74.15, 40.60),
             ("bay_ridge", -74.02, 40.70), ("hell_gate", -73.93, 40.80))
AHI = shapely.Polygon([(-76.5, 39.62)] + [(x, y) for _, x, y in FALL_LINE] + [(-73.5, 41.5), (-76.5, 41.5)])


def curve(da, ahi):
    return np.where(ahi, 3.12 * da ** 0.415, 2.22 * da ** 0.363)


def depth_bf(da, ahi):  # Bieger Table 3 bankfull depth
    return np.where(ahi, 0.26 * da ** 0.287, 0.24 * da ** 0.323)


def sample_fast(r, x, y, arr=None):
    """nearest-pixel sample through the full affine (works on rotated rasters too)."""
    if arr is None:
        arr = r.read(1)
    col, row = ~r.transform * (np.asarray(x), np.asarray(y))
    row = np.floor(row).astype(int); col = np.floor(col).astype(int)
    ok = (row >= 0) & (row < arr.shape[0]) & (col >= 0) & (col < arr.shape[1])
    out = np.full(len(row), np.nan)
    out[ok] = arr[row[ok], col[ok]]
    if r.nodata is not None:
        out[out == r.nodata] = np.nan
    return out


def read(kind):
    parts = [gpd.read_file(f) for f in sorted(TILES.glob(f"{kind}_*.geojson"))]
    g = pd.concat([p for p in parts if len(p)], ignore_index=True)
    g = gpd.GeoDataFrame(g, geometry="geometry", crs=4326).to_crs(CRS)
    g["geometry"] = g.geometry.make_valid()
    return g


def main():
    fl = gpd.read_parquet(W / "flowlines_nj2.parquet")
    paths = gpd.read_parquet(W / "inflow_paths.parquet")
    area = read("area"); wb = read("wb")
    print("areas", len(area), "waterbodies", len(wb), wb.ftype.value_counts().to_dict(), flush=True)
    # samples
    geoms, ids = [], []
    for nid, g in zip(fl.nhdplusid.values, fl.geometry.values):
        for ln in getattr(g, "geoms", [g]):
            if ln.geom_type != "LineString" or ln.length < 1:
                continue
            d = np.arange(STEP / 2, ln.length, STEP)
            geoms.append(shapely.line_interpolate_point(ln, d)); ids.append(np.full(len(d), nid))
    pts = np.concatenate(geoms); nid = np.concatenate(ids)
    S = pd.DataFrame({"nhdplusid": nid}).merge(
        fl[["nhdplusid", "gnis_name", "ftype", "totdasqkm", "levelpathi", "streamorde"]], on="nhdplusid", how="left")
    S["x"] = shapely.get_x(pts); S["y"] = shapely.get_y(pts)
    print(len(S), "samples", flush=True)
    # waterbody: open water (lake / reservoir / estuary) vs swamp
    wtree = shapely.STRtree(wb.geometry.values)
    pi, wi = wtree.query(pts, predicate="within")
    ft = wb.ftype.values[wi]
    S["in_open_wb"] = False; S["in_swamp"] = False
    S.loc[pi[np.isin(ft, (390, 436, 493))], "in_open_wb"] = True
    S.loc[pi[ft == 466], "in_swamp"] = True
    # area width
    polys = area.geometry.values; atree = shapely.STRtree(polys)
    pi, ai = atree.query(pts, predicate="within")
    S["w_area"] = np.nan
    # distance to the bank of the DISSOLVED area water (shared edges between adjacent area
    # polygons are not banks); boundary cut into short pieces for a nearest-neighbour tree;
    # beyond 60 m from a bank the width is >= 120 m (recorded as 999)
    water = shapely.union_all(polys)
    rings = []
    for pg in getattr(water, "geoms", [water]):
        for rg in [pg.exterior, *pg.interiors]:
            c = np.asarray(rg.coords)
            for i in range(0, len(c) - 1, 32):
                rings.append(shapely.LineString(c[i:i + 33]))
    btree = shapely.STRtree(rings)
    uniq = np.unique(pi)
    w = np.full(len(S), np.nan)
    w[uniq] = 999.0
    qi, qj = btree.query_nearest(pts[uniq], max_distance=60.0, return_distance=False, all_matches=False)
    dist = shapely.distance(pts[uniq][qi], np.asarray(rings, dtype=object)[qj])
    dd = pd.Series(dist).groupby(qi).min()
    w[uniq[dd.index.values]] = 2 * dd.values
    S["w_area"] = w
    ll = gpd.GeoSeries(pts, crs=CRS).to_crs(4326)
    S["ahi"] = shapely.contains_xy(AHI, ll.x.values, ll.y.values)
    S["w_curve"] = curve(S.totdasqkm.values, S.ahi.values)
    S["d_bf"] = depth_bf(S.totdasqkm.values, S.ahi.values)
    S["width"] = np.where(S.w_area.notna(), S.w_area, np.where(S.in_open_wb, np.inf, S.w_curve))
    S["width_src"] = np.where(S.w_area.notna(), "nhd_area", np.where(S.in_open_wb, "open_water", "curve"))
    # inflow paths
    on = set(paths.nhdplusid.astype("int64"))
    S["inflow"] = S.nhdplusid.isin(on)
    # first segment of each path is cut at the source: drop samples above the source point
    first = paths[paths.order == 0]
    for _, r in first.iterrows():
        sel = (S.nhdplusid == r.nhdplusid).values
        full = fl.loc[fl.nhdplusid == r.nhdplusid].geometry.iloc[0]
        if not sel.any():
            continue
        d_src = shapely.distance(r.geometry, pts[sel])
        S.loc[np.flatnonzero(sel)[d_src > 15], "inflow"] = False
    S["src_sites"] = ""
    for site, g in paths.groupby("site"):
        m = S.nhdplusid.isin(set(g.nhdplusid.astype("int64"))) & S.inflow
        S.loc[m, "src_sites"] += site + " "
    # MOTF
    with rasterio.open(ROOT / "data/validation_v4/sandy_motf_extent_v4.tif") as r:
        xy = gpd.GeoSeries(pts, crs=CRS).to_crs(r.crs)
        v = sample_fast(r, xy.x.values, xy.y.values)
        S["motf"] = np.nan_to_num(v) > 0
    # bed: coarse 25 m bed, min / max over 3 x 3 samples within +-12.5 m
    with rasterio.open(ROOT / "data/elevation_nj2/bed_nj2_coarse_25m.tif") as r:
        arr = r.read(1)
        zs = []
        for dx in (-12.5, 0, 12.5):
            for dy in (-12.5, 0, 12.5):
                zs.append(sample_fast(r, S.x.values + dx, S.y.values + dy, arr))
        zs = np.array(zs, dtype=float); S["bed_min"] = zs.min(0); S["bed_c"] = zs[4]
    # current cell size of the frozen mesh
    q = QT(4)
    c, s = np.cos(q.rot), np.sin(q.rot)
    X = c * (S.x - q.x0) + s * (S.y - q.y0); Y = -s * (S.x - q.x0) + c * (S.y - q.y0)
    lev = np.ones(len(S), int)
    for k in (1, 2, 3):
        d = q.dx / 2 ** (k - 1)
        r_ = np.clip((Y // d).astype(int), 0, q.split[k].shape[0] - 1)
        c_ = np.clip((X // d).astype(int), 0, q.split[k].shape[1] - 1)
        lev += q.split[k][r_, c_]
    S["cell_now"] = 200.0 / 2 ** (lev - 1)
    S.to_parquet(W / "samples.parquet")
    print(S.width_src.value_counts(), S.groupby("inflow").size(), flush=True)


if __name__ == "__main__":
    main()
