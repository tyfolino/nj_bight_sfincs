"""Whole forced line of one run: fast water (> 1 m deep) within 1 km of ANY forced cell, hourly h 18-60; output completeness."""
import sys, numpy as np, netCDF4, re
from datetime import datetime
from scipy.spatial import cKDTree
from pyproj import Transformer
I = Transformer.from_crs(32618, 4326, always_xy=True); R = sys.argv[1]
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
F = Faces(R + "/sfincs.nc"); x, y = np.asarray(F.x, float), np.asarray(F.y, float)
mk = np.asarray(netCDF4.Dataset(R + "/sfincs.nc")["mask"][:]).ravel().astype(int)
d = netCDF4.Dataset(R + "/sfincs_map.nc"); v = d.variables; zb = np.ma.filled(v["zb"][:], np.nan).ravel(); assert zb.size == x.size == mk.size
t = np.asarray(v["time"][:], float); un = v["time"].units; h = t / 3600 * {"s": 1, "m": 60, "h": 3600}[un[0]] + (datetime.fromisoformat(re.search(r"since (\S+ \S+)", un)[1]) - datetime(2012, 10, 28)).total_seconds() / 3600
last = np.ma.filled(v["zs"][-1], np.nan); print(R, "| map hours", h[0], "to", h[-1], "n", h.size, "| wet cells in the last frame", np.isfinite(last).sum())
f = np.flatnonzero(mk == 2); dd, _ = cKDTree(np.c_[x[f], y[f]]).query(np.c_[x, y], distance_upper_bound=1000); c = np.flatnonzero((dd <= 1000) & (mk > 0)); top = np.zeros(c.size); n3 = np.zeros(c.size, int); at = np.zeros(c.size)
for n in np.flatnonzero((h >= 18) & (h <= 60)):
    u, w, z = (np.ma.filled(v[k][n], np.nan).ravel()[c] for k in ("u", "v", "zs")); s = np.nan_to_num(np.where(z - zb[c] > 1, np.hypot(u, w), 0)); at = np.where(s > top, h[n], at); top = np.maximum(top, s); n3 += s > 3
print("forced", f.size, "cells within 1 km", c.size, "| cells ever > 3 m/s:", (top > 3).sum(), "> 4:", (top > 4).sum(), "> 5:", (top > 5).sum())
seen = []
for i in np.argsort(-top):
    if top[i] < 3 or len(seen) == 15: break
    X, Y = x[c[i]], y[c[i]]
    if any(np.hypot(X - a, Y - b) < 2000 for a, b in seen): continue
    seen.append((X, Y)); near = np.hypot(x[c] - X, y[c] - Y) < 2000; print("  top %.1f m/s at %.4f,%.4f h %.0f, bed %.1f; cells within 2 km > 3: %d, most hours > 3 there: %d of 43" % (top[i], *I.transform(X, Y), at[i], zb[c[i]], (top[near] > 3).sum(), n3[near].max()))
