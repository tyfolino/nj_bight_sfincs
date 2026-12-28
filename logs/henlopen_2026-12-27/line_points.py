"""Look: the nj30 forced line with the 3 km shift as chains of cells, and how far each save point stands from it; the steps along each chain."""
import netCDF4, numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pyproj import Transformer
import sys; sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
I = Transformer.from_crs(32618, 4326, always_xy=True); R = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"
F = Faces(R + "/sfincs.nc"); mk = F.mask.astype(int).copy(); e = np.load("/scratch/tpj8/henlopen_bed_2026-12-27/mask_shift3000.npy"); mk[e[:, 0]] = e[:, 1]
i = np.flatnonzero(mk == 2); P = np.c_[F.x[i], F.y[i]]; k = np.array(sorted(cKDTree(P).query_pairs(330))); d = np.hypot(*(P[k[:, 0]] - P[k[:, 1]]).T); k = k[d <= .8 * (F.size[i][k[:, 0]] + F.size[i][k[:, 1]])]
n, c = connected_components(coo_matrix((np.ones(len(k)), (k[:, 0], k[:, 1])), shape=(len(i),) * 2), directed=False)
with netCDF4.Dataset(R + "/sfincs_netbndbzsbzifile.nc") as b: B = np.c_[np.asarray(b["x"][:], float), np.asarray(b["y"][:], float)]; Z = np.asarray(b["zs"][:], float); print({v: b[v].shape for v in b.variables}, b["time"].units)
dd, j = cKDTree(P).query(B)
for q in np.argsort(-np.bincount(c)):
    s = c == q
    if s.sum() < 3: print("small chain", s.sum(), np.round(I.transform(*P[s][0]), 4)); continue
    m = c[j] == q; print(f"chain {q}: {s.sum()} cells, lon/lat box {np.round(I.transform(P[s, 0].min(), P[s, 1].min()), 3)} {np.round(I.transform(P[s, 0].max(), P[s, 1].max()), 3)}; save points {m.sum()}, distance from line m p50/p90/max {np.round(np.percentile(dd[m], [50, 90, 100])) if m.any() else '-'}")
print("points near the cape:"); X = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.07, 38.79)
for q in np.flatnonzero(np.hypot(*(B - X).T) < 9000): print(q, np.round(I.transform(*B[q]), 4), "from line", round(dd[q]), "peak", round(np.nanmax(Z[:, q]), 3))
