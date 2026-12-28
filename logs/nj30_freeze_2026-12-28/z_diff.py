"""Why is the registered 2012 bed's fingerprint not nj30c's? Tables, mask and face z, three ways."""
import numpy as np, netCDF4
from concurrent.futures import ThreadPoolExecutor
D = {"registered": "experiments/nj30_bed2012/_template_sealed", "nj30c": "/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount"}
A, B = (netCDF4.Dataset(p + "/sfincs.nc") for p in D.values())
for k in ("z", "mask", "level", "n", "m"):
    if k not in A.variables: continue
    p, q = (np.ma.filled(v[k][:].astype(float), np.nan).ravel() for v in (A, B)); d = ~((p == q) | (np.isnan(p) & np.isnan(q))); print(k, A[k].dtype, B[k].dtype, "differ", d.sum(), "max", np.nanmax(np.abs(p - q)[d]) if d.any() else 0, "NaN", np.isnan(p).sum(), np.isnan(q).sum())
    if k == "mask": mk = p
    if k == "z": dz, zp, zq = d, p, q
print("mask where z differs:", dict(zip(*np.unique(mk[dz], return_counts=True)))); i = np.flatnonzero(dz)[:8]; print("faces", i, "registered", zp[i], "nj30c", zq[i])
o = np.genfromtxt("data/nj30_design/mask_cape_3km.csv", delimiter=",", names=True); print("of them among the 599 changed flags:", np.isin(np.flatnonzero(dz), o["face"].astype(int)).sum())
S, R = (netCDF4.Dataset(p) for p in ("experiments/nj30/_subgrid_nj30_2012/sfincs_subgrid.nc", D["nj30c"] + "/sfincs_subgrid.nc")); print("tables: variables", len(S.variables), len(R.variables))
for k in S.variables:
    p, q = (v[k][:] for v in (S, R)); p, q = np.ma.filled(p, -9e9), np.ma.filled(q, -9e9); n = (p != q).sum() if p.shape == q.shape else -1
    if n: print("   table", k, "differs in", n, "max", np.abs(p - q).max() if n > 0 else (p.shape, q.shape))
F = netCDF4.Dataset("data/frozen_mesh_nj30/sfincs.nc"); f = np.ma.filled(F["z"][:].astype(float), np.nan).ravel(); print("frozen z equal: registered", (f == zp)[dz].sum(), "nj30c", (f == zq)[dz].sum(), "of", dz.sum())
