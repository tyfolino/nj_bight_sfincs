"""Shoreline wave-height census: how often hm0 exceeds SnapWave's own depth, and the Sea Bright faces.

    python shore_census.py <edges.npz (face centres)> <run> [<run> ...]

Per run, at 10-29 18:00 / 23:00 and 10-30 01:00: wave faces (hm0 > 0.1 m) with hm0 / snapwavedepth > 1, and at
the gammax = 2 clip (>= 2.8, i.e. Hrms = 2 h); then the faces <= 60 m from USGS SSS-NJ-MON-003WV (Sea Bright,
published Hs ~1.16 m at 10-30 00:28 GMT, SIR 2016-5085) at 10-30 00:00. Read-only, light. Same logic as the 12-17
inline checks in logs/wave_sensors_2026-12-17/sea_bright_published.txt."""

import sys

import netCDF4 as nc
import numpy as np
import pyproj
from scipy.spatial import cKDTree

z = np.load(sys.argv[1])
cx, cy = z["cx"], z["cy"]
x, y = pyproj.Transformer.from_crs(4326, 32618, always_xy=True).transform(-73.97304, 40.37222)
near = cKDTree(np.c_[cx, cy]).query_ball_point([x, y], 60)
for r in sys.argv[2:]:
    d = nc.Dataset(r + "/sfincs_map.nc")
    d.set_auto_mask(False)
    t = nc.num2date(d["time"][:], d["time"].units)
    print(f"== {r}")
    for k, tt in enumerate(t):
        if not ((tt.day == 29 and tt.hour in (18, 23)) or (tt.day == 30 and tt.hour == 1)):
            continue
        h, dep = d["hm0"][k, :], d["snapwavedepth"][k, :]
        ok = (np.abs(h) < 1e3) & (h > 0.1) & (dep > 0.05) & (np.abs(dep) < 1e3)
        q = h[ok] / dep[ok]
        print(f"   {str(tt)[5:16]}: wave faces {ok.sum():8d}; hm0/depth > 1: {np.sum(q > 1):7d} "
              f"({100 * np.mean(q > 1):.1f} %); >= 2.8: {np.sum(q >= 2.8):7d}; > 1 with hm0 > 1 m: "
              f"{np.sum((q > 1) & (h[ok] > 1)):6d}")
    k = [i for i, tt in enumerate(t) if tt.day == 30 and tt.hour == 0][0]
    print("   Sea Bright faces <= 60 m, 10-30 00:00 (USGS Hs ~1.16 m): dist / hm0 / tp / depth / ratio")
    for i in sorted(near, key=lambda i: np.hypot(cx[i] - x, cy[i] - y)):
        h, dep = d["hm0"][k, i], d["snapwavedepth"][k, i]
        if h > 0.3:
            print(f"     {np.hypot(cx[i] - x, cy[i] - y):3.0f} m  hm0 {h:.2f}  tp {d['tp'][k, i]:.1f}  "
                  f"depth {dep:.2f}  {h / max(dep, 1e-3):.2f}")
