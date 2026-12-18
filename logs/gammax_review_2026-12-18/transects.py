"""Cross-shore transects at the storm peak (map index 48 = 10-30 00:00) for gammax 2 / 1.0 / 0.6 (read-only, face subsets).
East-west line of faces through a latitude; per face: bed (face z_min from the map), SnapWave depth, hm0, tp, zs, |fw|."""

import sys

import netCDF4 as nc
import numpy as np
import pyproj

D = "/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/"
z = np.load(
    "/cache/home/tpj8/nj_bight_sfincs/logs/snapwave_score_2026-12-17/out/edges_warm.npz"
)
cx, cy, size, zb = z["cx"], z["cy"], z["size"], z["zb"]
tr = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)
K = int(sys.argv[1]) if len(sys.argv) > 1 else 48
sites = [
    ("Sea Bright sensor MON-003WV", 40.37222, -73.97304),
    ("Long Branch HWM 6121", 40.25700, -73.98800),
    ("Asbury Park (6124 lake outlet)", 40.2147, -74.0000),
    ("Seaside Heights", 39.9440, -74.0690),
    ("LBI Ship Bottom", 39.6430, -74.1770),
    ("Atlantic City", 39.3560, -74.4250),
]
sel = {}
for name, lat, lon in sites:
    x, y = tr.transform(lon, lat)
    m = (
        (np.abs(cy - y) <= size / 2)
        & (cx > x - 700)
        & (cx < x + 1500)
        & np.isfinite(zb)
    )
    i = np.flatnonzero(m)
    sel[name] = (i[np.argsort(cx[i])], x)
allf = np.unique(np.concatenate([v[0] for v in sel.values()]))
pos = {f: j for j, f in enumerate(allf)}
out = {}
for run in ["premier", "premier_gx10", "premier_gx06"]:
    d = nc.Dataset(D + run + "/sfincs_map.nc")
    d.set_auto_mask(False)
    out[run] = {
        v: d[v][K, :][allf]
        for v in ["hm0", "snapwavedepth", "zs", "tp", "fwx", "fwy", "hm0ig"]
    }
    d.close()
for name, (idx, x0) in sel.items():
    print(f"\n=== {name}: x relative to the site (m, east +), map index {K}")
    print(
        "     x   size    zb | depth gx2 1.0 0.6 |  hm0 gx2  1.0  0.6 | hm0/depth gx2 1.0 0.6 | tp gx2 |   zs gx2   1.0   0.6 | |fw| gx2  1.0  0.6 (N/m2) | hm0ig gx2 1.0 0.6"
    )
    for f in idx:
        j = pos[f]
        dep = [out[r]["snapwavedepth"][j] for r in out]
        h = [out[r]["hm0"][j] for r in out]
        zs = [out[r]["zs"][j] for r in out]
        fw = [np.hypot(out[r]["fwx"][j], out[r]["fwy"][j]) for r in out]
        ig = [out[r]["hm0ig"][j] for r in out]
        if zb[f] < -9 and (cx[f] - x0) % 200 > size[f]:
            continue
        print(
            f"{cx[f] - x0:6.0f} {size[f]:5.0f} {zb[f]:6.2f} | "
            + " ".join(f"{q:5.2f}" for q in dep)
            + " | "
            + " ".join(f"{q:5.2f}" for q in h)
            + " | "
            + " ".join(
                f"{a / max(b, 1e-3):5.2f}" if b > 0.02 else "    -"
                for a, b in zip(h, dep)
            )
            + f" | {out['premier']['tp'][j]:5.1f} | "
            + " ".join(f"{q:6.2f}" if abs(q) < 1e3 else "   dry" for q in zs)
            + " | "
            + " ".join(f"{q:7.1f}" for q in fw)
            + " | "
            + " ".join(f"{q:4.2f}" for q in ig)
        )
