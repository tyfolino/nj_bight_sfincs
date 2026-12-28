"""The two red lines of accept_domain on nj30: forced cells on beach ground, and inflows on dry ground."""
import sys, numpy as np, netCDF4
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
from scipy.spatial import cKDTree
from pyproj import Transformer
I = Transformer.from_crs(32618, 4326, always_xy=True); C = "/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount"
F = Faces("data/frozen_mesh_nj30/sfincs.nc"); O = Faces("/scratch/tpj8/rebuild_nj30_2026-12-22/frozen_mesh_nj30_candidate/sfincs.nc"); m, o = (np.asarray(q.mask).astype(int) for q in (F, O)); z = netCDF4.Dataset("data/frozen_mesh_nj30/sfincs.nc")["z"][:].filled(np.nan)
s = netCDF4.Dataset(C + "/sfincs_subgrid.nc"); zmin = s["z_zmin"][:].filled(np.nan); zb12 = netCDF4.Dataset(C + "/sfincs.nc")["z"][:].filled(np.nan)
for n, mk in (("built", o), ("frozen", m)):
    k = np.flatnonzero((mk == 2) & (z > -.5)); print(n, "forced cells with bed above -0.5:", k.size)
    for i in k: print("   face %d %.4f,%.4f size %d m bed %.2f (2012 mean %.2f, lowest %.2f)" % (i, *I.transform(F.x[i], F.y[i]), F.size[i], z[i], zb12[i], zmin[i]))
k = np.flatnonzero((m == 2) & (z > -.5)); d = netCDF4.Dataset(C + "/sfincs_map.nc"); near = np.flatnonzero((m > 0) & (cKDTree(np.c_[F.x[k], F.y[k]]).query(np.c_[F.x, F.y], distance_upper_bound=300)[0] <= 300)) if k.size else []
sp = np.array([np.nan_to_num(np.hypot(np.ma.filled(d["u"][n], np.nan).ravel()[near], np.ma.filled(d["v"][n], np.nan).ravel()[near])) for n in range(73)]); print("nj30c, cells within 300 m of them:", len(near), "top speed", sp.max().round(2), "at hour", int(sp.max(1).argmax()), "| p99 of the top per cell", np.percentile(sp.max(0), 99).round(2))
if len(near):
    zs = np.ma.filled(d["zs"][:, :], np.nan)[:, near] if False else np.array([np.ma.filled(d["zs"][n], np.nan).ravel()[near] for n in (36, 48, 60)]); print("water level there at h 36 / 48 / 60: median", np.nanmedian(zs, 1).round(2), "max", np.nanmax(zs, 1).round(2))
