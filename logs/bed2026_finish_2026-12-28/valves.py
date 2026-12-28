"""Every valve of the December 2026 sets on nj30: both ends on active, different cells."""
import sys, numpy as np; sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces; from scipy.spatial import cKDTree
F = Faces("data/frozen_mesh_nj30/sfincs.nc"); m = np.asarray(F.mask).astype(int); T = cKDTree(np.c_[F.x, F.y])
import netCDF4
R = np.radians(float(netCDF4.Dataset("data/frozen_mesh_nj30/sfincs.nc").getncattr("rotation"))); c, sn = np.cos(R), np.sin(R)
def cell(P):  # the cell whose square holds the point: the nearest centre is the wrong cell beside a change of cell size
    o, k = [], []
    for p in P:
        j = np.array(T.query_ball_point(p, 300)); dx, dy = p[0] - F.x[j], p[1] - F.y[j]; h = np.maximum(abs(dx * c + dy * sn), abs(-dx * sn + dy * c)) <= F.size[j] / 2 + .01; o.append(j[h][0] if h.any() else j[0]); k.append(h.any())
    return np.array(o), np.array(k)
for g in ("shut", "open"):
    for l in open(f"data/nj30_design/structures/sfincs_registry_2026-12-31_{g}_nj30.drn"): q = [float(x) for x in l.split()]; i, inside = cell(np.array([q[:2], q[2:4]])); print(g, l.strip(), "| cells", i, "size", F.size[i].round(0), "active", (m[i] > 0).all(), "inside", inside.all(), "OK" if (m[i] > 0).all() and i[0] != i[1] and inside.all() else "🔴")
