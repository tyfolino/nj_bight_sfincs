"""Mask only: move the shore end of the forced line D m down the beach from the cape; a straight line back to the present one. Switches on existing inactive cells in a drawn polygon, re-flags the outer layer. Writes mask_shift<D>.npy."""
import sys, netCDF4, numpy as np
from matplotlib.path import Path as MP
from pyproj import Transformer
from scipy.spatial import cKDTree
sys.path[:0] = ["logs/mesh_buffer_2026-12-22", "logs/refreeze_2026-10-06/structures"]
from faces import Faces
from weir_on_mesh import uv_links
N = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"; OUT = "/scratch/tpj8/henlopen_bed_2026-12-27/"; I = Transformer.from_crs(32618, 4326, always_xy=True)
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); F = Faces(N + "/sfincs.nc"); m0 = F.mask.astype(int)
with netCDF4.Dataset(N + "/sfincs.nc") as g: G = {k: np.asarray(g[k][:]) for k in ("n", "m", "level", "mask", "mu", "mu1", "mu2", "nu", "nu1", "nu2", "mesh2d_face_x", "mesh2d_face_y")}
nm, nmu, _ = uv_links(G); near = np.hypot(F.x - X, F.y - Y) < 9000; e = near[nm] & near[nmu]; a, b = nm[e], nmu[e]
with netCDF4.Dataset(N + "/sfincs_subgrid.nc") as t: z = t["z_zmin"][:].filled(np.nan); uz = t["uv_zmin"][:].filled(np.nan)[e]
fc = np.flatnonzero(near & (m0 == 2)); print("present line, by distance east of the cape:", [(int(F.x[i] - X), int(F.y[i] - Y)) for i in fc[np.argsort(F.x[fc])][::max(1, fc.size // 14)]])
sh = []       # the beach: for each 250 m south, the easternmost cell above 0.5 m
for s in range(0, 4001, 500): k = near & (np.abs(F.y - (Y - s)) < 60) & (z > 0.5); sh.append((-s, int(F.x[k].max() - X) if k.any() else None))
print("beach (north, east) m:", sh)
for D, A in ((1500, 2000), (3000, 4000)):
    w = fc[np.argmin(np.abs(F.x[fc] - X - A))]; xb = [q for s, q in sh if s == -D][0]; P = MP([(X - 450, Y + 150), (F.x[w], F.y[w]), (X + xb + 100, Y - D), (X + xb - 300, Y - D), (X - 450, Y - 300)])
    act = m0 > 0; new = near & ~act & P.contains_points(np.c_[F.x, F.y]); print(f"\nshift{D}: line from {[round(q, 4) for q in I.transform(X + xb, Y - D)]} to {[round(q, 4) for q in I.transform(F.x[w], F.y[w])]}; {new.sum()} cells on, levels {dict(zip(*[q.tolist() for q in np.unique(G['level'][new], return_counts=True)]))}, tables finite {np.isfinite(z[new]).mean():.3f}, ground {np.nanmin(z[new]):.1f} to {np.nanmax(z[new]):.1f}")
    act = act | (new & np.isfinite(z)); assert np.isfinite(uz[act[a] & act[b]]).all(); in_ = np.zeros(act.size, bool); in_[a[act[a] & ~act[b]]] = True; in_[b[act[b] & ~act[a]]] = True
    touched = np.zeros(act.size, bool); d, _ = cKDTree(np.c_[F.x[new], F.y[new]]).query(np.c_[F.x[near], F.y[near]]); touched[near] = d < 90
    mk = np.where(act, np.where(touched, np.where(in_ & (z < .5), 2, 1), m0), 0); mk[act & ~touched] = m0[act & ~touched]
    lone = np.flatnonzero((mk == 2) & touched); deg = np.bincount(a, (mk[b] == 1), act.size) + np.bincount(b, (mk[a] == 1), act.size); print("forced now", (mk == 2).sum(), "in the new stretch", lone.size, "without an active neighbour", int((deg[lone] == 0).sum()), "left forced inside", int(((mk == 2) & touched & ~in_).sum()))
    ch = np.flatnonzero(mk != m0); np.save(OUT + f"mask_shift{D}.npy", np.c_[ch, mk[ch]])
    gx, gy = np.meshgrid(np.arange(-500, A + 300, 100), np.arange(A * .6 + 200, -D - 300, -100)); s = np.flatnonzero(near); q = s[cKDTree(np.c_[F.x[s], F.y[s]]).query(np.c_[X + gx.ravel(), Y + gy.ravel()])[1]].reshape(gx.shape); print("\n".join("".join("." if mk[j] == 0 else "*" if mk[j] == 2 else "^" if z[j] > .5 else "o" for j in r) for r in q))
