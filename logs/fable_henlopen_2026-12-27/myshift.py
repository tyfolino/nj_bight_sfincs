"""Mask only: land the forced line on the Atlantic beach D m south of the cape, joining the present line A m east of it (straight).
Own version of the idea in logs/henlopen_2026-12-27/shift.py (same flag rule: forced = active, below +0.5 m, edge-adjacent to an inactive cell).
usage: myshift.py D A [D A ...]   writes mask_s<D>.npy here."""
import sys, netCDF4, numpy as np
from matplotlib.path import Path as MP
from pyproj import Transformer
from scipy.spatial import cKDTree
H = "/cache/home/tpj8/nj_bight_sfincs/"; sys.path[:0] = [H + "logs/mesh_buffer_2026-12-22", H + "logs/refreeze_2026-10-06/structures"]
from faces import Faces
from weir_on_mesh import uv_links
N = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"; I = Transformer.from_crs(32618, 4326, always_xy=True)
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); F = Faces(N + "/sfincs.nc"); m0 = F.mask.astype(int)
with netCDF4.Dataset(N + "/sfincs.nc") as g: G = {k: np.asarray(g[k][:]) for k in ("n", "m", "level", "mask", "mu", "mu1", "mu2", "nu", "nu1", "nu2", "mesh2d_face_x", "mesh2d_face_y")}
nm, nmu, _ = uv_links(G); near = np.hypot(F.x - X, F.y - Y) < 9000; e = near[nm] & near[nmu]; a, b = nm[e], nmu[e]
with netCDF4.Dataset(N + "/sfincs_subgrid.nc") as t: z = t["z_zmin"][:].filled(np.nan)
fc = np.flatnonzero(near & (m0 == 2)); P = sys.argv[1:]
for D, A in zip(map(float, P[::2]), map(float, P[1::2])):
    k = near & (np.abs(F.y - (Y - D)) < 60) & (z > 0.5); xb = F.x[k].max() - X
    w = fc[np.argmin(np.abs(F.x[fc] - X - A))]
    poly = MP([(X - 450, Y + 150), (F.x[w], F.y[w]), (X + xb + 100, Y - D), (X + xb - 300, Y - D), (X - 450, Y - 300)])
    act0 = m0 > 0; new = near & ~act0 & poly.contains_points(np.c_[F.x, F.y]) & np.isfinite(z); act = act0 | new
    edge = np.zeros(act.size, bool); edge[a[act[a] & ~act[b]]] = True; edge[b[act[b] & ~act[a]]] = True
    touched = np.zeros(act.size, bool); d_, _ = cKDTree(np.c_[F.x[new], F.y[new]]).query(np.c_[F.x[near], F.y[near]]); touched[near] = d_ < 90
    mk = m0.copy(); mk[new] = 1; mk[touched & act] = np.where(edge & (z < 0.5), 2, 1)[touched & act]
    f2 = np.flatnonzero((mk == 2) & touched); deg = np.bincount(a, mk[b] == 1, act.size) + np.bincount(b, mk[a] == 1, act.size)
    ch = np.flatnonzero(mk != m0); np.save(f"mask_s{int(D)}.npy", np.c_[ch, mk[ch]])
    lv, cn = np.unique(G["level"][new], return_counts=True); zz = z[f2]
    print(f"s{int(D)}: beach end {np.round(I.transform(X + xb, Y - D), 4)}, joins old line at {np.round(I.transform(F.x[w], F.y[w]), 4)}; cells on {new.sum()} by level {dict(zip(lv.tolist(), cn.tolist()))}; flags changed {ch.size}; forced total {(mk == 2).sum()} (was {(m0 == 2).sum()}); new-stretch forced {f2.size}, sizes {dict(zip(*[q.tolist() for q in np.unique(F.size[f2].round(), return_counts=True)]))}, orphan {int((deg[f2] == 0).sum())}; bed of new forced cells min/med/max {np.nanmin(zz):.1f}/{np.nanmedian(zz):.1f}/{np.nanmax(zz):.1f}; forced cells above -3 m: {(zz > -3).sum()}")
