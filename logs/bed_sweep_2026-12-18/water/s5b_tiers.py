"""S5b: what holds the bed along the A12 channels: a lidar WATER SURFACE, or a survey / carve? (read-only)

Every 8th S5 station (25 m): the thalweg (cross-section min, the same +-(max(w/2, 6.25) + 12.5) m section as
s5_channels.py) on each independent DEM: CUDEM 1/9" (2012-era topobathy; topographic lidar on these creeks), the
NJ 10 ft DEM (2014-19), the 2015-24 lidar mosaic (modern_land_2026), 3DEP 1/3" (dep3_v4).
A station's bed is a LIDAR SURFACE on a bed when the bed's thalweg is within 0.10 m of (or above) the lowest
topographic-DEM thalweg; CARVED when it is >= 0.30 m below every DEM; otherwise MIXED.
Above tide = thalweg above MHHW (or no MHHW).  Output: out/s5b_tiers.parquet, out/s5b_channels.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

import nj_sfincs  # noqa: F401

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
W = REPO / "logs/bed_sweep_2026-12-18/water"
D = REPO / "data"
SRC = {
    "cudem_nj": D / "elevation_v3/cudem_nj_v3.vrt",
    "cudem_de": D / "elevation_v4/cudem_delaware_v4.vrt",
    "nj10ft": D / "elevation_v4/nj_10ft_dem_v4.tif",
    "lidar1524": D / "elevation_modern_2026/modern_land_2026.tif",
    "dep3": D / "elevation_v4/dep3_v4.vrt",
}


def sample(path, X, Y):
    with rasterio.open(path) as s:
        e = s.crs.to_epsg() if s.crs else 4326
        e = 4269 if e in (5498, None) else e
        tr = Transformer.from_crs(32618, e, always_xy=True).transform
        xs, ys = tr(X.ravel(), Y.ravel())
        b = s.bounds
        ok = (xs >= b.left) & (xs <= b.right) & (ys >= b.bottom) & (ys <= b.top)
        v = np.full(X.size, np.nan)
        if ok.any():
            v[ok] = [q[0] for q in s.sample(zip(xs[ok], ys[ok]), masked=False)]
        if s.nodata is not None:
            v[v == s.nodata] = np.nan
    v[(v < -500) | (v > 500)] = np.nan
    return v.reshape(X.shape)


def main():
    S = pd.read_parquet(W / "out/s5_stations.parquet").reset_index(drop=True)
    S = S[S.groupby(["channel", "site"]).cumcount() % 8 == 0].reset_index(drop=True)
    P = S[["x", "y"]].to_numpy()
    T = np.zeros_like(P)
    for _, g in S.groupby(["channel", "site"]).groups.items():
        idx = np.asarray(g)
        if len(idx) > 2:
            T[idx] = np.gradient(P[idx], axis=0)
    T /= np.maximum(np.hypot(T[:, 0], T[:, 1]), 1e-9)[:, None]
    N = np.c_[-T[:, 1], T[:, 0]]
    hw = np.maximum(S.width.values / 2, 6.25) + 12.5
    o = np.linspace(-1, 1, 25)
    X = P[:, 0, None] + N[:, 0, None] * o * hw[:, None]
    Y = P[:, 1, None] + N[:, 1, None] * o * hw[:, None]
    for k, p in SRC.items():
        with np.errstate(all="ignore"):
            S[f"t_{k}"] = np.nanmin(sample(p, X, Y), 1)
        print(k, int(np.isfinite(S[f"t_{k}"]).sum()), "of", len(S), flush=True)
    dem2012 = S[["t_cudem_nj", "t_cudem_de", "t_nj10ft", "t_dep3"]].min(1)
    dem_all = S[[f"t_{k}" for k in SRC]].min(1)
    for bed, ref in [("2012", dem2012), ("2026", dem_all)]:
        t = S[f"t{bed}"]
        S[f"cls{bed}"] = np.where(
            t >= ref - 0.10, "LIDAR", np.where(t <= ref - 0.30, "CARVED", "MIXED")
        )
        S.loc[ref.isna(), f"cls{bed}"] = "NO-DEM"
    S["above_tide"] = ~(S.t2012 < S.mhhw)
    S.to_parquet(W / "out/s5b_tiers.parquet")
    g = S.groupby("channel")
    out = pd.DataFrame(
        dict(
            km=g.size() * 25 / 1000,
            above_tide_frac=g.above_tide.mean(),
            lidar2012_abovetide_frac=(S.cls2012.eq("LIDAR") & S.above_tide)
            .groupby(S.channel)
            .sum()
            / g.above_tide.sum().clip(lower=1),
            lidar2026_abovetide_frac=(S.cls2026.eq("LIDAR") & S.above_tide)
            .groupby(S.channel)
            .sum()
            / g.above_tide.sum().clip(lower=1),
            carved2012_frac=S.cls2012.eq("CARVED").groupby(S.channel).mean(),
            carved2026_frac=S.cls2026.eq("CARVED").groupby(S.channel).mean(),
        )
    )
    out.to_csv(W / "out/s5b_channels.csv", float_format="%.3f")
    print(out.to_string())


if __name__ == "__main__":
    main()
