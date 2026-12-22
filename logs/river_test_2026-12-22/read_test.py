"""Pre-storm tide of the river test, waves off. usage: NJ_DOMAIN=nj3r read_test.py run3=<dir> river_slope=<dir> river_width=<dir>
1 gauges: model / observed range, hours 12-36 (validate.tide_metrics).  2 tidal water below 80 % / 50 % of the open-water range (Fable b9's test).
3 beds against the Cohansey crowd-sourced soundings (not used in 3.0).  The first run is the reference."""
import sys
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer

from nj_sfincs.validate.core import open_run
from nj_sfincs.validate.metrics import tide_metrics

R = dict(a.split("=", 1) for a in sys.argv[1:])
B = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r")
PD = {"run3": B / "products/2012"} | {k: B / "products_river_2026-12-22" / k for k in ("river_slope", "river_width")}

rows = {}
for k, d in R.items():
    m = tide_metrics(open_run(Path(d)), Path(d))
    for key, v in m.items():
        if key.startswith("tide_obs_range_"):
            n = key[len("tide_obs_range_") : -2]
            r = rows.setdefault(n, {"obs_m": v})
            r[k] = m[f"tide_mod_range_{n}_m"] / v if v else np.nan
            r[k + " lag"] = m.get(f"phase_lag_{n}_min")
t = pd.DataFrame(rows).T.astype(float)
t.to_csv(Path(__file__).with_name("gauge_ranges.csv"))
ks = list(R)
print("1. model / observed tide range (gauges below 0.8 in the reference first)")
t = t[~t.index.str.startswith("sss_")]  # storm sensors: no full tide in the window
low = t[ks[0]] < 0.8
print(pd.concat([t[low].sort_values(ks[0]), t[~low].sort_values(ks[0])]).round(2).to_string())
for name, q in (("below 0.8 in the reference", low), ("the others", ~low)):
    print(f"  {name} (n {int(q.sum())}), mean |ratio - 1|: " + ", ".join(f"{k} {(t.loc[q, k] - 1).abs().mean():.3f}" for k in ks))
for k in ks[1:]:
    w = (t[k] - 1).abs() - (t[ks[0]] - 1).abs()
    print(f"  {k}: moved > 0.05 further from observed: {list(t.index[(w > 0.05) & ~low])}; above 1.1: {list(t.index[(t[k] > 1.1) & (t[ks[0]] <= 1.1)])}")

g = netCDF4.Dataset(Path(R[ks[0]]) / "sfincs.nc")
x, y = np.asarray(g["mesh2d_face_x"][:]), np.asarray(g["mesh2d_face_y"][:])
lev = np.asarray(g["level"][:]).astype(int)
A = (200 / 2.0 ** (lev - lev.min())) ** 2 / 1e6


def at(p, x, y):
    with rasterio.open(p) as d:
        c, r = ~d.transform * (np.asarray(x), np.asarray(y))
        c, r = np.floor(c).astype(int), np.floor(r).astype(int)
        ok = (c >= 0) & (r >= 0) & (c < d.width) & (r < d.height)
        out = np.full(len(c), np.nan, "f4")
        if ok.any():
            r0, c0 = r[ok].min(), c[ok].min()
            w = rasterio.windows.Window(c0, r0, c[ok].max() - c0 + 1, r[ok].max() - r0 + 1)
            out[ok] = d.read(1, window=w, masked=True).astype("f4").filled(np.nan)[r[ok] - r0, c[ok] - c0]
    return out


gt = at(B / "datums/mhhw_navd88_nj3r.tif", x, y) - at(B / "datums/mllw_navd88_nj3r.tif", x, y)
tid = (at(B / "datums/tidal_nj3r.tif", x, y) == 1) & (gt > 0.3)
rel, hi, wet = {}, {}, tid.copy()
for k, d in R.items():
    v = netCDF4.Dataset(Path(d) / "sfincs_map.nc")["zs"]
    lo_, hi_ = np.full(len(x), np.inf, "f4"), np.full(len(x), -np.inf, "f4")
    for i in range(4, 30):
        a = np.ma.filled(v[i].astype("f4"), np.nan)
        wet &= np.isfinite(a) & (a > -100)
        lo_, hi_ = np.fmin(lo_, a), np.fmax(hi_, a)
    rel[k], hi[k] = (hi_ - lo_) / gt, hi_
zm = np.asarray(netCDF4.Dataset(Path(R[ks[0]]) / "sfincs_subgrid.nc")["z_zmin"][:])
print("\n2. tidal water wet in all runs, hours 4-29, range against open water: km2 below 0.8 / below 0.5 (Fable's 12-22 count for run 3, slightly other mask: 225 / 75)")
for k in ks:
    rr = rel[k] / np.median(rel[k][wet & (zm < -6)])
    dh = (hi[k] - hi[ks[0]])[wet & (np.abs(hi[k] - hi[ks[0]]) > 0.02)]
    print(f"  {k:12s} {A[wet & (rr < 0.8)].sum():6.1f} / {A[wet & (rr < 0.5)].sum():6.1f}   high water vs {ks[0]}: median {np.median(dh) if len(dh) else 0:+.2f} m where it moved > 2 cm")

c = pd.read_csv("logs/cohansey_sources_2026-10-22/csb_mllw.csv")
cx, cy = Transformer.from_crs(4326, 32618, always_xy=True).transform(c.lon.values, c.lat.values)
ml = at(B / "datums/mllw_navd88_nj3r.tif", cx, cy)
print("\n3. Cohansey crowd-sourced soundings, bed depth below MLLW minus sounding [m] (soundings lack the draft offset, so true depths are a little deeper)")
for k in ks:
    z = np.fmin.reduce([at(PD[k] / f"{f}.tif", cx, cy) for f in ("pass1", "r4_continuity", "r5_sections", "r7_crossings")])
    e = (ml - z) - c.depth_mllw_min_m.values
    e = e[np.isfinite(e)]
    print(f"  {k:12s} n {len(e)}  median {np.median(e):+.2f}  RMSE {np.sqrt(np.mean(e**2)):.2f}")
