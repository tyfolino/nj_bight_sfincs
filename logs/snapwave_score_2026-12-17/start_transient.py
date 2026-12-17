"""Start-up flood census: wet faces whose storm peak water level is set in the FIRST 6 h (hourly zs, h 0-6 vs
h 7-end) by > 5 cm, or that are wet early and never again; the Highlands tile (5 km square at -74.027, 40.489)
separately. Read-only, light (one hourly zs slice at a time).

    python start_transient.py <edges.npz (face centres)> <run> [<run> ...]

The same logic produced logs/snapwave_full72_2026-12-14/out/premier_start_transient.txt (12-17, inline)."""

import sys

import netCDF4 as nc
import numpy as np
import pyproj

z = np.load(sys.argv[1])
lon, lat = pyproj.Transformer.from_crs(32618, 4326, always_xy=True).transform(z["cx"], z["cy"])
hl = (np.abs(lon + 74.027) < 0.03) & (np.abs(lat - 40.489) < 0.023)
for r in sys.argv[2:]:
    d = nc.Dataset(r + "/sfincs_map.nc")
    d.set_auto_mask(False)
    zb = d["zb"][:]
    e = np.full(zb.shape, -1e9)
    late = np.full(zb.shape, -1e9)
    for t in range(d["zs"].shape[0]):
        zs = d["zs"][t, :]
        zs = np.where((np.abs(zs) < 1e3) & (zs > zb + 0.01), zs, -1e9)
        if t <= 6:
            e = np.maximum(e, zs)
        else:
            late = np.maximum(late, zs)
    s = (e > -1e8) & (e > late + 0.05)
    never = s & (late < -1e8)
    both = s & ~never
    mx = np.max((e - late)[both]) if both.any() else 0.0
    print(f"{r}\n   faces {s.sum()} ({never.sum()} never wet again); Highlands tile {int((s & hl).sum())}; "
          f"max excess where wet later {mx:.2f} m")
