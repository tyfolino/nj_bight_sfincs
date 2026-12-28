"""Hourly top speed near the cape in the unfinished run, where it sits, and Model 2.x at the same hours."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
A = "p4-nowaves+river-iv+struct-registry2012"
R = {"2.x": "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
     "nj30": "/scratch/tpj8/sandy_nj30_2026-12-26/" + A, "nj30b": "/scratch/tpj8/sandy_nj30b_2026-12-27/" + A + "-fairmount"}
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True); X, Y = T.transform(-75.0898, 38.8025)
for k, d in R.items():
    F = Faces(d + "/sfincs.nc"); s = np.flatnonzero((np.hypot(F.x - X, F.y - Y) < 1200) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1; f = np.flatnonzero(F.mask == 2)
    z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][lo:hi].filled(np.nan)[s - lo]; print(k)
    with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
        for i in range(18, 73, 1):
            if i >= m["zs"].shape[0]: break
            g = lambda v: np.ma.filled(m[v][i, lo:hi], np.nan)[s - lo]; zs = g("zs")
            if not np.isfinite(zs).any(): break
            u, v = g("u"), g("v"); sp = np.where(zs - z > 1, np.hypot(u, v), 0); q = int(np.nanargmax(sp)); lonlat = I.transform(F.x[s[q]], F.y[s[q]])
            if k == "nj30b" or i % 6 == 0: print(f"  h {i}: top {sp[q]:.2f} m/s (u {u[q]:.1f} v {v[q]:.1f}) at {lonlat[0]:.4f},{lonlat[1]:.4f} ground {z[q]:.1f}, {np.hypot(F.x[f]-F.x[s[q]], F.y[f]-F.y[s[q]]).min():.0f} m from forced; cells > 5 m/s {(sp > 5).sum()}; lowest wet level {np.nanmin(np.where(zs - z > 1, zs, np.nan)):.2f} median {np.nanmedian(zs[zs - z > 1]):.2f}")
