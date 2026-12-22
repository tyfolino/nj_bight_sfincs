"""Main-channel flow area and conveyance up the Delaware, 3.0 vs 2.x, per 2.5 km: links whose two faces both lie in the river (bed < -2 m, one
connected body), from the uv tables at 0 m. Area = sum(w * h * w) / length; K = same with h^(5/3) / n."""
import nj_sfincs  # noqa: F401
import glob
import netCDF4 as nc
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
E = "experiments/"
R = {"3.0": E + "nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012",
     "2.x": [p for p in glob.glob(E + "nj2w_bed2012_final/p4-nowaves*") if "era5" not in p][0]}
P = np.array([(452000, 4386500), (462000, 4400500), (469000, 4407000), (480000, 4413500), (486500, 4416000), (490000, 4424000), (497000, 4429500),
              (505000, 4431500), (515500, 4436500), (521500, 4442500), (518700, 4450500)], float)
d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.arange(0, d[-1], 100)
C = cKDTree(np.c_[np.interp(q, d, P[:, 0]), np.interp(q, d, P[:, 1])])
B = np.arange(20, 100, 2.5); out = {}
for k, p in R.items():
    g = nc.Dataset(p + "/sfincs.nc"); s = nc.Dataset(p + "/sfincs_subgrid.nc")
    x, y = np.asarray(g["mesh2d_face_x"][:]), np.asarray(g["mesh2d_face_y"][:]); lev = np.asarray(g["level"][:]).astype(int)
    dx = 200 / 2.0 ** (lev - lev.min())
    i = np.where((x > 455000) & (x < 524000) & (y > 4395000) & (y < 4453000))[0]
    zmin, zmax = np.asarray(s["z_zmin"][:])[i], np.asarray(s["z_zmax"][:])[i]; vm = np.asarray(s["z_volmax"][:])[i]
    zl = np.asarray(s["z_level"][i.min() : i.max() + 1])[i - i.min()]
    n = zl.shape[1]; a = dx[i] ** 2
    idx = np.clip((zl < 0).sum(1) - 1, 0, n - 2); r = np.arange(len(i))
    f = np.clip((0 - zl[r, idx]) / np.maximum(zl[r, idx + 1] - zl[r, idx], 1e-6), 0, 1)
    v = (idx + f) / (n - 1) * vm; v = np.where(zmax < 0, vm - zmax * a, np.where(zmin > 0, 0, v))
    dep = v / a
    T = cKDTree(np.c_[x[i], y[i]]); w = np.where(dep > 2)[0]  # river body: mean depth > 2 m, touching
    pr = cKDTree(np.c_[x[i][w], y[i][w]]).query_pairs(80, output_type="ndarray")
    lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(w),) * 2))[1]
    w = w[lab == np.bincount(lab).argmax()]
    rr, j = C.query(np.c_[x[i][w], y[i][w]]); km = q[j] / 1e3; ok = rr < 2500
    out[k] = [(np.sum((v[w] * ok)[(km >= b) & (km < b + 2.5)]) / 2500, np.sum((a[w] * dep[w] ** (5 / 3) * ok)[(km >= b) & (km < b + 2.5)]) / 2500 / 0.02) for b in B]
print("km      area 3.0 / 2.x [m2]   ratio | conveyance ratio")
for b, u, v in zip(B, out["3.0"], out["2.x"]):
    print(f"{b:5.1f}  {u[0]:8.0f} {v[0]:8.0f}   {u[0] / v[0]:.2f}  | {u[1] / v[1]:.2f}")
