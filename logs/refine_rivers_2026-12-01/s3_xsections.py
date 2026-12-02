#!/usr/bin/env python
"""Step 3 (user 12-01, "how narrow are the creeks that are getting backed up?"): measure the
channel width at and just downstream of each river SOURCE, on 1/9" CUDEM (NJ: cudem_nj_v3,
DE / PA: cudem_delaware_v4), across the NHDPlus HR flowline at 0, 100, 250, 500, 1000 m along
the traced path. Thalweg = lowest pixel within +-25 m of the line; WATER-EDGE width =
contiguous span <= thalweg + 0.3 m; BANK width = contiguous span <= thalweg + Bieger bankfull
depth. Read-only. Writes xsections.csv in this dir."""
from pathlib import Path
import geopandas as gpd, numpy as np, pandas as pd, rasterio, shapely
from pyproj import Transformer

HERE = Path(__file__).parent; ROOT = HERE.parents[1]
W = Path("/scratch/tpj8/nhdplus_hr/work")
DEMS = [ROOT / "data/elevation_v3/cudem_nj_v3.vrt", ROOT / "data/elevation_v4/nj_10ft_dem_v4.tif",
        ROOT / "data/elevation_v4/cudem_delaware_v4.vrt"]
DEM_NAMES = ("cudem_nj_1/9", "nj_10ft_2014-19 (water=0)", "cudem_de_1/9")
ALONG = (0, 100, 250, 500, 1000)
HALF = 80.0
TR = {}


def sample(src, x, y):
    epsg = src.crs.to_epsg() or 5498
    if epsg not in TR:
        TR[epsg] = Transformer.from_crs(32618, src.crs, always_xy=True)
    lon, lat = TR[epsg].transform(x, y)
    v = np.array([a[0] for a in src.sample(zip(lon, lat))], float)
    v[(v <= -9000) | (v > 1e30) | ~np.isfinite(v)] = np.nan
    return v


def span(z, i0, lev):
    if not np.isfinite(z[i0]):
        return np.nan
    a = i0
    while a > 0 and np.isfinite(z[a - 1]) and z[a - 1] <= lev:
        a -= 1
    b = i0
    while b < len(z) - 1 and np.isfinite(z[b + 1]) and z[b + 1] <= lev:
        b += 1
    if a == 0 or b == len(z) - 1:
        return np.inf  # still below the level at the profile end: wider than 2 x HALF
    return float(b - a + 1)


def main():
    paths = gpd.read_parquet(W / "inflow_paths.parquet")
    snap = pd.read_csv(HERE / "sources_snap.csv", dtype={"site": str})
    srcs = [rasterio.open(d) for d in DEMS]
    rows = []
    for site, g in paths.groupby("site"):
        g = g.sort_values("order")
        # the path in flow order: concatenate the ordered segments' coordinates
        cs = []
        for gg in g.geometry.values[:60]:
            for part in getattr(gg, "geoms", [gg]):
                cs.extend(part.coords)
        line = shapely.LineString(cs)
        s0 = 0.0
        da = g.totdasqkm.values[0]
        for a in ALONG:
            d = s0 + a
            if d > line.length - 5:
                continue
            p0 = line.interpolate(d); p1 = line.interpolate(max(d - 10, 0)); p2 = line.interpolate(min(d + 10, line.length))
            tx, ty = p2.x - p1.x, p2.y - p1.y; n = np.hypot(tx, ty); nx, ny = -ty / n, tx / n
            o = np.arange(-HALF, HALF + 1, 1.0)
            xs, ys = p0.x + o * nx, p0.y + o * ny
            for k, src in enumerate(srcs):
                z = sample(src, xs, ys)
                if np.isnan(z).mean() <= 0.3:
                    break
            win = np.abs(o) <= 25
            if np.all(np.isnan(z[win])):
                continue
            i0 = np.flatnonzero(win)[np.nanargmin(z[win])]
            zt = z[i0]
            ahi = bool(g.get("ahi", pd.Series([False])).iloc[0]) if "ahi" in g else False
            dbf = 0.24 * da ** 0.323
            rows.append({"site": site, "river": g.river.iloc[0], "along_m": a, "da_km2": round(da, 1),
                         "thalweg_z": round(zt, 2), "w_wateredge": span(z, i0, zt + 0.3),
                         "w_bank": span(z, i0, zt + dbf), "d_bf": round(dbf, 2),
                         "flat_px": int(np.sum(np.abs(z - zt) < 0.05)), "dem": DEM_NAMES[k]})
    X = pd.DataFrame(rows)
    X.to_csv(HERE / "xsections.csv", index=False)
    print(X.groupby(["site", "river"])[["w_wateredge", "w_bank"]].median().to_string())


if __name__ == "__main__":
    main()
