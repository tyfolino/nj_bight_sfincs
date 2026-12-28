"""Forced-level steps along the WHOLE nj30 forced line: each mask==2 face takes its level from its two nearest support points
(inverse distance, engine rule sfincs_boundaries.f90 ~505-590); list the jumps between neighbouring forced faces and the gaps in the support points."""
import sys, numpy as np, netCDF4
from scipy.spatial import cKDTree
from pyproj import Transformer
I = Transformer.from_crs(32618, 4326, always_xy=True)
R = sys.argv[1]; MASK = sys.argv[2] if len(sys.argv) > 2 else None
with netCDF4.Dataset(R + "/sfincs.nc") as d:
    v = d.variables; mk = np.asarray(v["mask"][:]).ravel().astype(int); lev = np.asarray(v["level"][:]).ravel()
    fx, fy = (np.asarray(v[k][:], float).ravel() for k in (("mesh2d_face_x", "mesh2d_face_y") if "mesh2d_face_x" in v else ("x", "y")))
if MASK:
    e = np.load(MASK); e = e if e.shape[1] == 2 else e.T; mk[e[:, 0].astype(int)] = e[:, 1]
with netCDF4.Dataset(R + "/sfincs_netbndbzsbzifile.nc") as b:
    bx, by = np.asarray(b["x"][:], float), np.asarray(b["y"][:], float); zs = np.asarray(b["zs"][:], float); t = np.asarray(b["time"][:], float); print(b["time"].units, "support points", bx.size)
if zs.shape[0] != t.size: zs = zs.T
k = (t >= 18 * 60) & (t <= 60 * 60) if "minutes since 2012-10-28" in str(netCDF4.Dataset(R + "/sfincs_netbndbzsbzifile.nc")["time"].units) else slice(None); zs = zs[k]; t = t[k]
i = np.flatnonzero(mk == 2); x, y = fx[i], fy[i]; dd, jj = cKDTree(np.c_[bx, by]).query(np.c_[x, y], k=2); w = dd[:, 1] / dd.sum(1)
L = zs[:, jj[:, 0]] * w + zs[:, jj[:, 1]] * (1 - w)
size = np.array([200, 100, 50, 25, 12.5])[np.clip(lev[i].astype(int) - lev.min(), 0, 4)]
P = np.array(sorted(cKDTree(np.c_[x, y]).query_pairs(320))); dist = np.hypot(*(np.c_[x, y][P[:, 0]] - np.c_[x, y][P[:, 1]]).T); near = dist <= 0.75 * (size[P[:, 0]] + size[P[:, 1]]); P = P[near]
J = np.abs(L[:, P[:, 0]] - L[:, P[:, 1]]); jm = J.max(0); print("forced", i.size, "pairs", len(P), "size check", np.unique(size, return_counts=True), "| jump m: p50 p99 max", np.round(np.percentile(jm, [50, 99, 100]), 3), "| pairs > 0.03:", (jm > .03).sum(), "> 0.05:", (jm > .05).sum())
seen = []
for q in np.argsort(-jm):
    if jm[q] < 0.03: break
    a, c = P[q]; X, Y = (x[a] + x[c]) / 2, (y[a] + y[c]) / 2
    if any(np.hypot(X - s[0], Y - s[1]) < 700 for s in seen): continue
    seen.append((X, Y)); lo, la = I.transform(X, Y)
    print(f"  step {jm[q]:.3f} m at {lo:.4f},{la:.4f} h {t[J[:, q].argmax()] / 60:.0f}; cell {size[a]:.0f} m; points {sorted(jj[a])} -> {sorted(jj[c])}, {dd[a, 0] / 1000:.1f}/{dd[a, 1] / 1000:.1f} km away")
far = dd[:, 0]; print("distance forced cell -> nearest point km: p50 p99 max", np.round(np.percentile(far, [50, 99, 100]) / 1000, 2))
