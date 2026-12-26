"""Highest water level (zsmax, whole run) at each mark (highest face and median of wet faces within 50 m) and on the ocean side within 400 m of the lowest pass, in each run; and cell size from the face area."""
import sys, numpy as np, netCDF4 as nc
from scipy.spatial import cKDTree
M = {6121: (585722.259, 4456769.662, 4.176, 585744, 4456721), 6122: (584326.809, 4453977.858, 3.139, 585330, 4453818), 6123: (585102.709, 4453500.116, 3.536, 585330, 4453818), 6124: (583978.367, 4452053.038, 3.2, 585330, 4453818)}
name, p = sys.argv[1:3]; d = nc.Dataset(p + "/sfincs_map.nc"); d.set_auto_mask(False); fn = d["mesh2d_face_nodes"][:] - 1; X, Y = d["mesh2d_node_x"][:], d["mesh2d_node_y"][:]; x, y = X[fn].mean(1), Y[fn].mean(1)
box = np.where((x > 582500) & (x < 588500) & (y > 4450000) & (y < 4459000))[0]; lo, hi = box.min(), box.max() + 1; px, py = X[fn[box]], Y[fn[box]]
size = np.sqrt(.5 * abs(sum(px[:, i] * py[:, (i + 1) % 4] - px[:, (i + 1) % 4] * py[:, i] for i in range(4)))); z = np.stack([d["zsmax"][i, lo:hi][box - lo] for i in range(d["zsmax"].shape[0])]).astype("f8"); z[(z < -90) | (z > 90)] = np.nan
zm = np.nanmax(np.where(np.isnan(z), -99, z), 0); zm[zm < -90] = np.nan; T = cKDTree(np.c_[x[box], y[box]]); zb = d["zb"][lo:hi][box - lo]
for m, (a, b, o, c, e) in M.items():
    f = np.array(T.query_ball_point((a, b), 50)); w = np.isfinite(zm[f]) & (zm[f] > zb[f] + .01); s = np.array(T.query_ball_point((c, e), 400)); s = s[(x[box][s] > c + 20) & (zb[s] < 2)]
    print(f"{name:12s} {m} obs {o:.2f} | cells {np.median(size[f]):.1f} m, wet {w.sum()}/{len(f)} | highest {np.nanmax(np.where(w, zm[f], np.nan)) if w.any() else np.nan:.2f}, median {np.nanmedian(zm[f][w]) if w.any() else np.nan:.2f} | sea side of the pass: median peak {np.nanmedian(zm[s]):.2f}, highest {np.nanmax(zm[s]):.2f} ({len(s)} cells)")
