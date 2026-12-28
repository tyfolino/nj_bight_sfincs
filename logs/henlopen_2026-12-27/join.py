"""Fast cells (> 4 m/s, depth > 1 m) in the bay mouth away from the cape (1.2-10 km), hours 25-54: how many cells, cell-hours, where, how far from the forced line; cuts and the full runs."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
I = Transformer.from_crs(32618, 4326, always_xy=True); X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); W = "/scratch/tpj8/henlopen_2026-12-27/"; A = "p4-nowaves+river-iv+struct-registry2012"
R = {"full nj30": "/scratch/tpj8/sandy_nj30_2026-12-26/" + A, "full nj30b": "/scratch/tpj8/sandy_nj30b_2026-12-27/" + A + "-fairmount", "full 2.x": "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"}
n = sys.argv[1]; d = R.get(n, W + n); F = Faces(d + "/sfincs.nc"); r = np.hypot(F.x - X, F.y - Y); s = np.flatnonzero((r < 10000) & (r > 1200) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1; z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][lo:hi].filled(np.nan)[s - lo]; f = np.flatnonzero(F.mask == 2); h0 = 0 if n in R else 18; H = np.zeros(s.size, int); M = np.zeros(s.size); hr = []
with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
    for h in range(25, 55):
        i = h - h0
        if i >= m["zs"].shape[0]: break
        g = lambda v: np.ma.filled(m[v][i, lo:hi], np.nan)[s - lo]; zs = g("zs")
        if not np.isfinite(zs).any(): break
        sp = np.nan_to_num(np.where(zs - z > 1, np.hypot(g("u"), g("v")), 0)); H += sp > 4; M = np.maximum(M, sp); hr.append(round(float(sp.max()), 1))
q = s[H > 0]; print(f"{n}: {q.size} cells ever > 4 m/s, {H.sum()} cell-hours; hourly top from h 25 {hr}")
for c in np.argsort(-H)[:4]:
    if H[c]: j = s[c]; print(f"    {H[c]} h, max {M[c]:.1f} at {tuple(round(float(v), 4) for v in I.transform(F.x[j], F.y[j]))}, ground {z[c]:.1f}, {np.hypot(F.x[f]-F.x[j], F.y[f]-F.y[j]).min():.0f} m from forced, {r[j]/1000:.1f} km from cape")
