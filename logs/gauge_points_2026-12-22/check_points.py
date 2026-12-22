"""Do the moved 3.0 gauge points read the tide of the deep water beside them? (2026-12-22, ~40 s)

Published point, moved point, and "deep" = median of the 30 nearest faces with bed below -5 m (within 1.5 km), hourly map.
Tide = hours 12-36 (before the surge); all other gauges whose range is > 0.1 m short of the deep water are listed too.

    python check_points.py [run_dir]      # default: run 3; give the first nj30 run to re-check on the new mesh
"""
import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np
from pyproj import Transformer

import nj_sfincs  # noqa: F401
from nj_sfincs.domain import DOMAINS, NJ30_MOVED_GAUGES

run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012"
dom = DOMAINS["nj3r_bed2012c"]
tr = Transformer.from_crs(4326, dom.epsg, always_xy=True)
s, m = nc.Dataset(run / "sfincs.nc"), nc.Dataset(run / "sfincs_map.nc")
s.set_auto_mask(False)
m.set_auto_mask(False)
x, y = np.asarray(s["mesh2d_face_x"][:]), np.asarray(s["mesh2d_face_y"][:])
zb = np.asarray(m["zb"][:] if m["zb"].ndim == 1 else m["zb"][0])
sel, rows = [], []
for g in dom.obs_gauges:
    a = tr.transform(g.lon, g.lat)
    f = np.where((np.abs(x - a[0]) < 1500) & (np.abs(y - a[1]) < 1500))[0]
    d = np.hypot(x[f] - a[0], y[f] - a[1])
    deep = f[np.argsort(np.where(zb[f] < -5, d, np.inf))][: min(30, int((zb[f] < -5).sum()))]
    pts = {"published": [f[np.argmin(d)]], "deep": list(deep)}
    if g.name in NJ30_MOVED_GAUGES:
        b = tr.transform(*NJ30_MOVED_GAUGES[g.name])
        pts["moved"] = [f[np.argmin(np.hypot(x[f] - b[0], y[f] - b[1]))]]
    for tag, ff in pts.items():
        if ff:
            rows.append((g.name, tag, slice(len(sel), len(sel) + len(ff))))
            sel += ff
sel = np.array(sel)
Z = np.stack([np.asarray(m["zs"][k])[sel] for k in range(m["zs"].shape[0])])
Z = np.where(np.abs(Z) > 50, np.nan, Z)
out = {}
for n, tag, q in rows:
    z = np.nanmedian(Z[:, q], axis=1)
    out.setdefault(n, {})[tag] = (np.median(zb[sel[q]]), np.nanmax(z[12:37]), np.nanmin(z[12:37]), np.nanmin(z), np.nanmax(z))
print(f"{'gauge':30s}{'point':11s}{'bed':>7s}{'high':>7s}{'low':>7s}{'range':>7s}{'run low':>9s}{'peak':>7s}")
for n, v in out.items():
    short = "deep" in v and (v["deep"][1] - v["deep"][2]) - (v["published"][1] - v["published"][2]) > 0.1
    if n in NJ30_MOVED_GAUGES or short or n in ("noaa_bergen_point", "usgs_tidal_south_amboy", "sss_arthur_kill_mouth"):
        for tag in ("published", "moved", "deep"):
            if tag in v:
                b, hi, lo, rl, pk = v[tag]
                print(f"{n:30s}{tag:11s}{b:7.2f}{hi:7.2f}{lo:7.2f}{hi - lo:7.2f}{rl:9.2f}{pk:7.2f}")
