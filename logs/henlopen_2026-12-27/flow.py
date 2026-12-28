"""Speed and spin around the Cape Henlopen low-water patch. usage: flow.py name=dir ..."""
import sys
import netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
T = Transformer.from_crs(4326, 32618, always_xy=True); X, Y = T.transform(-75.0898, 38.8025)
for a in sys.argv[1:]:
    k, d = a.split("=", 1); F = Faces(d + "/sfincs.nc"); th = np.radians(F.a["rotation"])
    s = np.flatnonzero((np.hypot(F.x - X, F.y - Y) < 700) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1
    with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
        UV = next(p for p in (("u", "v"), ("uvel", "vvel"), ("velocity_x", "velocity_y")) if p[0] in m.variables)
        n = m["zs"].shape[0]; pick = np.unique(np.linspace(0, n - 1, 13).astype(int)); t = m["time"][:]
        g = lambda v: np.stack([np.ma.filled(m[v][int(i), lo:hi], np.nan)[s - lo] for i in pick])
        print(k, [v for v in m.variables if m[v].ndim == 2][:12]); zs, u, v = g("zs"), g(UV[0]), g(UV[1])
    sp = np.hypot(u, v); print(f"{k}: {s.size} active cells in 700 m, sizes {np.unique(F.size[s], return_counts=True)}, forced {(F.mask[s]==2).sum()}")
    for j, i in enumerate(pick):
        if np.isfinite(zs[j]).any():
            q = np.nanargmin(zs[j]); print(f"  t {float(t[i])/3600:5.1f} h  level min {zs[j][q]:6.2f} median {np.nanmedian(zs[j]):5.2f}  speed max {np.nanmax(sp[j]):5.2f} p90 {np.nanpercentile(sp[j],90):4.2f} median {np.nanmedian(sp[j]):4.2f} m/s")
    # map of velocity (frame u,v) at last pick
    c = s[np.argmin(np.hypot(F.x[s] - X, F.y[s] - Y))]; L = F.lev[c]; print("  last time, rows top = +n: level | u v")
    ix = {(F.m[q], F.n[q], F.lev[q]): r for r, q in enumerate(s)}
    for dn in range(6, -7, -1):
        row = []
        for dm in range(-7, 9):
            r = ix.get((F.m[c] + dm, F.n[c] + dn, L)); row.append("       .       " if r is None or not np.isfinite(zs[-1][r]) else f"{zs[-1][r]:5.1f}|{u[-1][r]:4.1f} {v[-1][r]:4.1f}")
        print("  ", " ".join(row))
