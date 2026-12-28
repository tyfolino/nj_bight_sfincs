"""Whole cut, not only the cape: hourly top speed (depth > 1 m) within 10 km of the cape and at the new shore end; the lasting fast cells anywhere; Lewes, mid mouth, Brandywine-ish levels against Model 2.x's cut."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True); X, Y = T.transform(-75.0865, 38.7996); E = {"shift1500": (-75.0888, 38.7861), "shift3000": (-75.0863, 38.7726)}
for n in sys.argv[1:]:
    d = "/scratch/tpj8/henlopen_2026-12-27/" + n; F = Faces(d + "/sfincs.nc"); z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan); m = netCDF4.Dataset(d + "/sfincs_map.nc"); r = np.hypot(F.x - X, F.y - Y); w = r < 10000; ex, ey = T.transform(*E.get(n, (-75.0888, 38.7861))); se = np.hypot(F.x - ex, F.y - ey) < 700; A, B, C = [], [], []; cnt = np.zeros(F.x.size, "i2"); L = {}
    P = {k: int(np.argmin(np.where((F.mask > 0) & (z < -4), np.hypot(F.x - x, F.y - y), 1e12))) for k, (x, y) in {"Lewes": T.transform(-75.119, 38.783), "mid mouth": T.transform(-75.03, 38.86), "bay 20 km in": T.transform(-75.17, 39.03)}.items()}
    for i in range(1, m["zs"].shape[0]):
        zs = np.ma.filled(m["zs"][i], np.nan)
        if not np.isfinite(zs).any(): break
        sp = np.where((zs - z > 1) & (F.mask > 0), np.hypot(np.ma.filled(m["u"][i], 0), np.ma.filled(m["v"][i], 0)), 0); A.append(round(float(sp[w].max()), 1)); B.append(round(float(sp[se].max()), 1)); C.append(round(float(sp.max()), 1)); cnt += sp > 4
        for k, c in P.items(): L.setdefault(k, []).append(round(float(zs[c]), 2))
    q = np.flatnonzero(cnt >= 3); print(f"{n}: within 10 km {A}\n   new shore end {B}\n   whole cut {C}; cells > 4 m/s at 3+ hours: {len(q)}", [tuple(round(float(v), 3) for v in I.transform(F.x[c], F.y[c])) for c in q[:3]]); [print("  ", k, v) for k, v in L.items()]
