"""Top depth-averaged speed (water > 1 m) within 1 km of each forced-level step, hourly through a full Sandy run."""
import sys, glob, numpy as np, netCDF4
from scipy.spatial import cKDTree
from pyproj import Transformer
T = Transformer.from_crs(4326, 32618, always_xy=True); R = sys.argv[1]
P = {"Barnegat N": (-74.0547, 39.7498), "Barnegat N2": (-74.0629, 39.7386), "cape 4 km": (-75.0425, 38.8163), "cape 3 km": (-75.0516, 38.8128), "Sandy Hk N": (-73.9050, 40.5472), "Sandy Hk S": (-73.9385, 40.4826), "LBI a": (-74.1838, 39.6086), "LBI b": (-74.1878, 39.5995), "LBI c": (-74.1133, 39.6939), "CapeMay a": (-74.8625, 38.8830), "CapeMay b": (-74.8837, 38.8738), "control 39.45": (-74.2900, 39.4500)}
d = netCDF4.Dataset(R + "/sfincs_map.nc"); v = d.variables
zb = np.asarray(v["zb"][:]).ravel(); sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces; F = Faces(R + "/sfincs.nc"); fx, fy = np.asarray(F.x, float), np.asarray(F.y, float); assert fx.size == zb.size; tr = cKDTree(np.c_[fx, fy])
I = {k: np.asarray(tr.query_ball_point(T.transform(*q), 1000)) for k, q in P.items()}; lo = np.unique(np.concatenate(list(I.values()))); pos = {k: np.searchsorted(lo, i) for k, i in I.items()}
t = np.asarray(v["time"][:], float); un = v["time"].units; from datetime import datetime; import re
h = t / 3600 * {"s": 1, "m": 60, "h": 3600}[un[0]] + (datetime.fromisoformat(re.search(r"since (\S+ \S+)", un)[1]) - datetime(2012, 10, 28)).total_seconds() / 3600
K = [n for n in range(len(h)) if 18 <= h[n] <= 60]; S = {k: [] for k in P}
for n in K:
    u, w, z = (np.ma.filled(v[q][n], np.nan).ravel()[lo] for q in ("u", "v", "zs")); s = np.where(z - zb[lo] > 1, np.hypot(u, w), 0); s = np.nan_to_num(s)
    for k in P: S[k].append(s[pos[k]])
print(R.split("/")[-2] if "scratch" in R else "2.x", "hours", round(h[K[0]]), round(h[K[-1]]))
for k in P: a = np.array(S[k]); m = a.max(1); print(f"  {k:14s} top {m.max():5.2f} m/s (h {h[K[int(m.argmax())]]:.0f}), median hour {np.median(m):.2f}, cell-hours > 3: {(a > 3).sum()}, > 4: {(a > 4).sum()}")
