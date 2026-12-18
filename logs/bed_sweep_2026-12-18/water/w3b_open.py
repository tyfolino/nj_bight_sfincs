"""W3b: the OPEN test done properly, along the mapped line through each crest (read-only).

w3's "min within 6 m" can reach past a narrow road onto the channel beyond it. Here, for every candidate with a
consequence >= low (out/decided.parquet), the profile ALONG the nearest mapped line (NHDPlus HR flowline or OSM
waterway within 30 m) is read on the bed and on every independent source: stations every 1.5625 m over +-40 m, each
the minimum of a +-6 m cross-section. The SILL of a profile = its maximum within +-20 m of the bed's crest station
(the level water must top to pass). OPEN_<src> = that source's sill <= the bed's sill - 0.50 m (it sees a way
through the ridge). Sources are read on clipped, non-boundless windows in their own CRS (the bed through its
rotated affine). Output: out/open_profiles.parquet
"""

from __future__ import annotations

import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from pyproj import Transformer
from rasterio.windows import Window
from shapely import STRtree

import nj_sfincs  # noqa: F401

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
W = REPO / "logs/bed_sweep_2026-12-18/water"
D = REPO / "data"
BEDS = {
    "2012": REPO
    / "experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/subgrid/dep_subgrid_merged.tif",
    "2026": REPO
    / "experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif",
}
IND = {
    "cudem_nj": D / "elevation_v3/cudem_nj_v3.vrt",
    "cudem_de": D / "elevation_v4/cudem_delaware_v4.vrt",
    "nj10ft": D / "elevation_v4/nj_10ft_dem_v4.tif",
    "lidar1524": D / "elevation_modern_2026/modern_land_2026.tif",
    "ehydro_latest": D / "elevation_modern_2026/ehydro_latest_2026.tif",
}


class Any:
    """Window sampler for a raster in any CRS (rotated or not): clipped window, nearest pixel via ~affine."""

    def __init__(self, p):
        self.s = rasterio.open(p)
        e = self.s.crs.to_epsg() if self.s.crs else 4326
        e = 4269 if e in (5498, None) else e
        self.tr = Transformer.from_crs(32618, e, always_xy=True).transform
        self.inv = ~self.s.transform
        self.nd = self.s.nodata

    def __call__(self, X, Y):
        xs, ys = self.tr(np.ravel(X), np.ravel(Y))
        c, r = self.inv * (xs, ys)
        c, r = np.floor(c).astype(np.int64), np.floor(r).astype(np.int64)
        out = np.full(c.shape, np.nan, np.float32)
        ok = (c >= 0) & (r >= 0) & (c < self.s.width) & (r < self.s.height)
        if ok.any():
            c0, c1, r0, r1 = c[ok].min(), c[ok].max() + 1, r[ok].min(), r[ok].max() + 1
            a = self.s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype(
                np.float32
            )
            out[ok] = a[r[ok] - r0, c[ok] - c0]
        if self.nd is not None:
            out[out == np.float32(self.nd)] = np.nan
        out[(out < -500) | (out > 500)] = np.nan
        return out.reshape(np.shape(X))


def main():
    t0 = time.time()
    C = pd.read_parquet(W / "out/decided.parquet")
    C = C[C.consequence != "nil"].copy()
    fl = gpd.read_parquet(D / "nhdplus_hr/work/flowlines_nj2.parquet")
    ww = pyogrio.read_dataframe(
        W / "cache/osm_lines.gpkg", columns=["waterway"], where="waterway IS NOT NULL"
    )
    ww = ww.to_crs(32618)
    ww = ww[
        ww.waterway.isin(
            [
                "river",
                "stream",
                "canal",
                "drain",
                "ditch",
                "tidal_channel",
                "brook",
                "culvert",
            ]
        )
    ]
    lines = np.r_[fl.geometry.values, ww.geometry.values]
    tree = STRtree(lines)
    beds = {b: Any(p) for b, p in BEDS.items()}
    srcs = {k: Any(p) for k, p in IND.items()}
    rows = []
    for n, (i, r) in enumerate(C.iterrows()):
        rec = dict(idx=i)
        k = tree.query_nearest(shapely.Point(r.x, r.y), max_distance=30.0)
        if not len(k):
            rec["line"] = False
            rows.append(rec)
            continue
        ln = lines[k[0]]
        s0 = ln.project(shapely.Point(r.x, r.y))
        sa = np.arange(-40, 40.01, 1.5625)
        P = shapely.get_coordinates(
            shapely.line_interpolate_point(ln, np.clip(s0 + sa, 0, ln.length))
        )
        T = np.gradient(P, axis=0)
        T /= np.maximum(np.hypot(T[:, 0], T[:, 1]), 1e-9)[:, None]
        N = np.c_[-T[:, 1], T[:, 0]]
        o = np.arange(-6, 6.01, 1.5)
        X, Y = P[:, 0, None] + N[:, 0, None] * o, P[:, 1, None] + N[:, 1, None] * o
        with np.errstate(all="ignore"):
            pb = np.nanmin(beds[r.bed](X, Y), 1)
        mid = len(sa) // 2
        z = pb[mid - 13 : mid + 14]
        if not np.isfinite(z).any():
            rec["line"] = False
            rows.append(rec)
            continue
        ic = mid - 13 + int(np.nanargmax(z))
        win = slice(max(ic - 13, 0), ic + 14)
        rec.update(
            line=True,
            bed_sill=float(np.nanmax(pb[win])),
            bed_up=float(np.nanmin(pb[: max(ic - 6, 1)])),
            bed_dn=float(np.nanmin(pb[ic + 6 :])) if ic + 6 < len(pb) else np.nan,
            crest_lon=float(
                Transformer.from_crs(32618, 4326, always_xy=True).transform(*P[ic])[0]
            ),
            crest_lat=float(
                Transformer.from_crs(32618, 4326, always_xy=True).transform(*P[ic])[1]
            ),
        )
        for kname, s in srcs.items():
            with np.errstate(all="ignore"):
                ps = np.nanmin(s(X, Y), 1)
            v = ps[win]
            rec[f"sill_{kname}"] = (
                float(np.nanmax(v)) if np.isfinite(v).sum() >= 0.6 * len(v) else np.nan
            )
        ob = "2026" if r.bed == "2012" else "2012"
        with np.errstate(all="ignore"):
            po = np.nanmin(beds[ob](X, Y), 1)
        rec["sill_other_bed"] = float(np.nanmax(po[win]))
        rows.append(rec)
        if n % 100 == 0:
            print(n, len(C), f"{time.time() - t0:.0f}s", flush=True)
    pd.DataFrame(rows).to_parquet(W / "out/open_profiles.parquet")
    print("done", len(rows), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
