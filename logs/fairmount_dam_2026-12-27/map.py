"""Mesh cells round Fairmount Dam: lowest / highest ground per 25 m cell (nj30, 2012 tables), N up."""
import sys
import netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
S = sys.argv[1] if len(sys.argv) > 1 else "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"
F = Faces(S + "/sfincs.nc"); T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True)
x0, y0 = T.transform(-75.1850, 39.9672); s = np.flatnonzero((abs(F.x - x0) < 420) & (abs(F.y - y0) < 330) & (F.mask > 0))
d = netCDF4.Dataset(S + "/sfincs_subgrid.nc"); lo, hi = d["z_zmin"][:].filled(np.nan)[s], d["z_zmax"][:].filled(np.nan)[s]
print(s.size, "cells, sizes", np.unique(F.size[s].round(1), return_counts=True)); g = {(F.m[q], F.n[q]): r for r, q in enumerate(s) if F.lev[q] == F.nlev or F.size[q] < 26}
m = sorted({k[0] for k in g}); n = sorted({k[1] for k in g}, reverse=True); mm = range(min(m), max(m) + 1)
print("columns m, lon of every 4th:", [(k, round(float(I.transform(F.x[s[g[next(q for q in g if q[0] == k)]]], y0)[0]), 5)) for k in mm if k % 4 == 0 and any(q[0] == k for q in g)])
for j in n:
    row = [g.get((k, j)) for k in mm]; r = next(v for v in row if v is not None); print(f"{j} {I.transform(F.x[s[r]], F.y[s[r]])[1]:.5f}", " ".join("  .  " if v is None else f"{lo[v]:5.1f}" for v in row))
