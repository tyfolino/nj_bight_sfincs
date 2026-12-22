"""Checks on the small-area builds. usage: check_smoke.py <cohansey|union>"""
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds

box = sys.argv[1]
R = Path("/scratch/tpj8/river_test_2026-12-22/smoke") / box
LIVE = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/2012")
M = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/datums/mllw_navd88_nj3r.tif")
with rasterio.open(R / "river_slope/pass1.tif") as d:
    T, sh, bb = d.transform, d.shape, d.bounds


def rd(p, nearest=True):
    with rasterio.open(p) as d:
        w = from_bounds(*bb, d.transform)
        return d.read(1, window=w, out_shape=sh, boundless=True, masked=True).astype("f4").filled(np.nan)


def final(d):
    z = rd(d / "pass1.tif")
    for f in ("r4_continuity", "r5_sections", "r7_crossings"):
        z = np.where(np.isfinite(z), np.fmin(z, rd(d / f"{f}.tif")), z)
    return z


old = final(LIVE)
new = {k: final(R / k) for k in ("river_slope", "river_width")}
km2 = 9e-6
for k, z in new.items():
    dz = z - old
    print(f"{k}: deeper by > 5 cm {np.sum(dz < -0.05) * km2:.2f} km2 (median {np.nanmedian(dz[dz < -0.05]):.2f}), shallower {np.sum(dz > 0.05) * km2:.2f} km2"
          f" (median {np.nanmedian(dz[dz > 0.05]) if (dz > .05).any() else 0:+.2f}, max {np.nanmax(dz):+.2f}); lowest {np.nanmin(z):.2f} (old {np.nanmin(old):.2f})")  # fmt: skip
ml = rd(M)
S = pd.read_parquet(R / "river_slope/r5_profile.parquet")
W = pd.read_parquet(R / "river_width/r5_profile.parquet")
S["axis_w"] = W["axis"]
for lp in S[S.tidal].groupby("lp").size().sort_values(ascending=False).index[:2]:
    g = S[S.lp == lp].sort_values("s")
    print(f"\npath {lp:.0f}: {g.s.max() / 1e3:.1f} km; km | half width | measured depth (kind) | assumed axis slope / width | DEEPEST bed below MLLW within 100 m: old, slope, width")
    for km in np.arange(0, g.s.max() / 1e3 + 0.01, max(1.0, round(g.s.max() / 25e3))):
        i = (g.s / 1e3 - km).abs().idxmin()
        q = g.loc[i]
        c, r = int((q.x - T.c) / T.a), int((q.y - T.f) / T.e)
        n = 34
        w = np.s_[max(r - n, 0) : r + n, max(c - n, 0) : c + n]
        dep = [np.nanpercentile(ml[w] - z[w], 98) if np.isfinite(z[w]).any() else np.nan for z in (old, new["river_slope"], new["river_width"])]
        print(f"{km:5.1f} {q.half_sm:6.0f}  {q.measured:5.2f} ({int(q.kind)})   {q.axis:5.2f} / {q.axis_w:5.2f}    {dep[0]:5.2f} {dep[1]:5.2f} {dep[2]:5.2f}")
if box == "union":
    a, b = gpd.read_parquet(R / "river_slope/r6_lakes.parquet"), pd.read_csv(LIVE / "r6_lakes.csv")
    a = a.merge(b[["Permanent_Identifier", "r6", "tidal_frac"]], on="Permanent_Identifier")
    print("\nlakes that now hold a pool and did not before:")
    print(a[~a.r6].sort_values("area", ascending=False)[["Permanent_Identifier", "pool", "tidal_frac", "area"]].head(8).round(2).to_string())
    L = rd(R / "river_slope/r6_lakes.tif")
    print("lake raster max", np.nanmax(L).round(2), "km2 painted", round(np.isfinite(L).sum() * km2, 2))
