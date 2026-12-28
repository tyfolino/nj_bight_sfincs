"""Hourly top speed within 1.5 km of the cape in a storm variant; hours since 10-28 00:00."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
d = "/scratch/tpj8/henlopen_2026-12-27/" + sys.argv[1]; F = Faces(d + "/sfincs.nc"); I = Transformer.from_crs(32618, 4326, always_xy=True)
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0898, 38.8025); s = np.flatnonzero((np.hypot(F.x - X, F.y - Y) < 1500) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1
z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][lo:hi].filled(np.nan)[s - lo]; o = []; w = (0, 0)
with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
    for i in range(m["zs"].shape[0]):
        g = lambda v: np.ma.filled(m[v][i, lo:hi], np.nan)[s - lo]; zs = g("zs"); sp = np.where(zs - z > 1, np.hypot(g("u"), g("v")), 0); q = int(np.nanargmax(sp)); o.append(round(float(sp[q]), 1)); w = max(w, (float(sp[q]), q, 18 + i, int((sp > 5).sum()), float(np.nanmin(np.where(zs - z > 1, zs, np.nan)))))
q = s[w[1]]; print("top speed, hourly from h 18:", o); print(f"worst {w[0]:.1f} m/s at h {w[2]}, {[round(float(v), 4) for v in I.transform(F.x[q], F.y[q])]}, ground {z[w[1]]:.1f}; cells > 5 m/s {w[3]}; lowest level then {w[4]:.2f}")
