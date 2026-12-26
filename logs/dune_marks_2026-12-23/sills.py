"""Lowest pass (minimax sill) from the ocean to each Monmouth mark, as each model's own subgrid tables see it: the still-water level that would reach the mark over ground.
Links = the engine's uv points (nj_sfincs.sea_level.uv_pairs), height = uv_zmin; box = Long Branch - Deal."""
import sys, numpy as np, xarray as xr
from nj_sfincs.sea_level import uv_pairs
M = {6121: (585722.259, 4456769.662, 4.176), 6122: (584326.809, 4453977.858, 3.139), 6123: (585102.709, 4453500.116, 3.536), 6124: (583978.367, 4452053.038, 3.2)}
name, grid, sub = sys.argv[1:4]; g = xr.open_dataset(grid, decode_cf=False); s = xr.open_dataset(sub, decode_cf=False)
fn = g["mesh2d_face_nodes"].values - 1; X, Y = g["mesh2d_node_x"].values, g["mesh2d_node_y"].values; x = (X[fn[:, 0]] + X[fn[:, 2]]) / 2; y = (Y[fn[:, 0]] + Y[fn[:, 2]]) / 2; dx = abs(X[fn[:, 0]] - X[fn[:, 2]])
nm, nmu = uv_pairs(*(g[v].values.astype("i8") - (v[-1] in "12") for v in ("mu", "mu1", "mu2", "nu", "nu1", "nu2"))); uz = s["uv_zmin"].values; assert len(uz) == len(nm), (len(uz), len(nm))
box = (x > 582500) & (x < 590500) & (y > 4450000) & (y < 4459000) & (g["mask"].values > 0 if "mask" in g else True); k = box[nm] & box[nmu]; a, b, z = nm[k], nmu[k], uz[k]
o = np.argsort(z, kind="stable"); par = np.arange(len(x))
def root(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
idx = np.where(box)[0]; ocean = idx[np.argmin((x[idx] - 589500) ** 2 + (y[idx] - 4454500) ** 2)]; from scipy.spatial import cKDTree; T = cKDTree(np.c_[x[idx], y[idx]])
near = {m: idx[T.query_ball_point(v[:2], 50)] for m, v in M.items()}; done = {}
for e in o:                                                             # Kruskal: join links from the lowest; the link that joins the mark to the ocean is the pass
    ra, rb = root(a[e]), root(b[e])
    if ra == rb: continue
    par[ra] = rb; r = root(ocean)
    if r != root(a[e]): continue
    for m in M:
        if m not in done and any(root(f) == r for f in near[m]): done[m] = (z[e], (x[a[e]] + x[b[e]]) / 2, (y[a[e]] + y[b[e]]) / 2, dx[a[e]], dx[b[e]])
    if len(done) == len(M): break
for m, v in M.items():
    f = near[m]; p = done.get(m); print(f"{name:14s} {m} obs {v[2]:.2f} | faces within 50 m: {len(f)}, size {dx[f].min():.1f}-{dx[f].max():.1f} m, ground mean {np.mean(s['z_zmax'].values[f]*0 + s['z_zmin'].values[f]):.2f} (lowest pixel) | lowest pass from the ocean {p[0]:.2f} m at ({p[1]:.0f}, {p[2]:.0f}), cells {p[3]:.1f}/{p[4]:.1f} m" if p else f"{name} {m}: not connected")
