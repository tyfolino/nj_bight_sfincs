"""Where do the soak-in (curve number) inputs of the registered arm and nj30c differ?"""
import sys, numpy as np, netCDF4
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
A = "experiments/nj30_bed2012/p4-nowaves+river-iv+struct-registry2012"; B = "/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount"
F = Faces(A + "/sfincs.nc"); m = np.asarray(F.mask).astype(int); a, b = (netCDF4.Dataset(p + "/sfincs_cnb.nc") for p in (A, B)); own = np.genfromtxt("data/nj30_design/mask_cape_3km.csv", delimiter=",", names=True)["face"].astype(int); al = np.zeros(m.size, bool)
print({k: v.shape for k, v in a.variables.items()}, "faces", m.size, "active", (m > 0).sum())
for k in a.variables:
    p, q = (np.ma.filled(v[k][:].astype(float), np.nan).ravel() for v in (a, b)); d = ~((p == q) | (np.isnan(p) & np.isnan(q)))
    if p.size == m.size: i = np.flatnonzero(d)
    else: i = np.flatnonzero(m > 0)[d]
    al[i] = True; print(k, d.sum(), "among the 599 flags", np.isin(i, own).sum(), "| registered", np.unique(p[d].round(3))[:8], "nj30c", np.unique(q[d].round(3))[:8])
z = np.ma.filled(netCDF4.Dataset(A + "/sfincs_subgrid.nc")["z_zmax"][:], np.nan); print("box x %.0f-%.0f y %.0f-%.0f; active %d; land above 0.8 m anywhere in the cell: %d" % (F.x[al].min(), F.x[al].max(), F.y[al].min(), F.y[al].max(), (m[al] > 0).sum(), (z[al] > .8).sum()))
