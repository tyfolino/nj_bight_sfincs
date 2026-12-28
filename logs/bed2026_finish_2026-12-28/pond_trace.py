"""Trace the two berms and the five structures off the fitted slides; ground along them, tie-ins, closure at the crest, and the 3.0 cells beside them."""
import json, sys, numpy as np, netCDF4
from PIL import Image
from pyproj import Transformer
from scipy import ndimage as nd
from scipy.spatial import cKDTree
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
W = "/scratch/tpj8/higbee_docs_2026-12-28"; Z = np.load(f"{W}/fit.npz"); v, yel = Z["v"], Z["yel"]; U = Transformer.from_crs(3857, 32618, always_xy=True); LL = Transformer.from_crs(32618, 4326, always_xy=True)
utm = lambda p: np.array(U.transform(v[0] + v[2] * np.asarray(p, float)[:, 0], v[1] - v[2] * np.asarray(p, float)[:, 1])).T
length = lambda q: np.hypot(*np.diff(q, axis=0).T).sum()
# east + south berm: follow the yellow line between hand-read guide points, taking the mean of the yellow pixels beside each step
guide = np.array([(436, 370), (440, 400), (447, 430), (432, 455), (430, 470), (448, 495), (469, 520), (468, 535), (440, 548), (390, 559), (350, 553), (318, 551)], float); Y = np.argwhere(yel)[:, ::-1].astype(float); T = cKDTree(Y); E = []
for a, b in zip(guide[:-1], guide[1:]):
    for f in np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / 4)), endpoint=False): p = a + f * (b - a); i = T.query_ball_point(p, 5); E.append(Y[i].mean(0) if i else p)
E.append(guide[-1]); E = np.array(E); miss = np.array([T.query(p)[0] for p in E]); east = utm(E); print("east berm: %d points, all within %.1f px of yellow; length %.0f m = %.0f ft" % (len(E), miss.max(), length(east), length(east) / .3048))
# slide 10's drawing -> slide map: shared corners of the east berm (NE corner, pinch, outer bulge, south turn, west end)
S2 = np.array([(1290, 432), (1268, 690), (1387, 870), (1190, 966), (930, 950)], float); S1 = np.array([(436, 370), (428, 463), (470, 526), (400, 559), (312, 551)], float); A = np.vstack([np.c_[S2[:, 0], 0 * S2[:, 0], np.ones(5), np.zeros(5)], np.c_[0 * S2[:, 0], S2[:, 1], np.zeros(5), np.ones(5)]]); c, *_ = np.linalg.lstsq(np.c_[S2.ravel("F"), A[:, 2:]], S1.ravel("F"), rcond=None); to1 = lambda p: c[0] * np.asarray(p, float) + c[1:]
print("slide 10 -> map: scale %.4f, corner misses (m) %s" % (c[0], (np.hypot(*(to1(S2) - S1).T) * v[2] * .778).round(0)))
north = utm(to1([(995, 470), (1122, 470)])); print("north berm as drawn: %.0f m = %.0f ft (NJDEP 851 ft); both %.0f ft (NJDEP 6,861 ft 'berm system')" % (length(north), length(north) / .3048, (length(north) + length(east)) / .3048))
dots = utm(to1([(1058, 474), (1315, 592), (1321, 618), (1334, 803), (1278, 948)])); names = ["north", "east creek 1", "east creek 2", "east", "south"]
d = np.load("/scratch/tpj8/bed2026_pond_creek.npz"); k = [q for q in d.files if "south_nj" in q][0]; g, b, res = d[k], d["b"], float(d["res"]); at = lambda q: g[np.clip(((b[3] - q[:, 1]) / res).astype(int), 0, g.shape[0] - 1), np.clip(((q[:, 0] - b[0]) / res).astype(int), 0, g.shape[1] - 1)]
def den(q, s=3.0): return np.vstack([p + (r - p) * np.linspace(0, 1, max(2, int(np.hypot(*(r - p)) / s)), endpoint=False)[:, None] for p, r in zip(q[:-1], q[1:])] + [q[-1:]])
for n, q, cr in (("east", east, 2.286), ("north", north, 1.981)): z = at(den(q)); print(n, "2018 ground along it p5/50/95", np.nanpercentile(z, [5, 50, 95]).round(2), "| at its two ends", at(q[[0, -1]]).round(2), "crest", cr, "| length already above the crest %.0f m" % ((z > cr).mean() * length(q)))
yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]; cx, cy = b[0] + (xx + .5) * res, b[3] - (yy + .5) * res
wall = np.zeros(g.shape, bool)
for q in (east, north): p = den(q, 1.0); wall[((b[3] - p[:, 1]) / res).astype(int), ((p[:, 0] - b[0]) / res).astype(int)] = True
wall = nd.binary_dilation(wall, iterations=1); sea = (503450.0, 4310990.0); si = int((b[3] - sea[1]) / res), int((sea[0] - b[0]) / res); beh = (504300.0, 4311200.0); bi = int((b[3] - beh[1]) / res), int((beh[0] - b[0]) / res); print("seed in the restored marsh, ground", g[si].round(2), "| seed behind the berm", g[bi].round(2))
for lev in (1.0, 1.5, 1.98, 2.28):
    for w, t in ((np.zeros_like(wall), "no berm"), (wall, "berm")): l, _ = nd.label((g < lev) & ~w); m = l == l[si]; print("  level %.2f %-8s marsh side connects %.2f km2; reaches behind the berm: %s" % (lev, t, m.sum() * res**2 / 1e6 if l[si] else 0, bool(l[si] and l[bi] == l[si])))
F = Faces("data/frozen_mesh_nj30/sfincs.nc"); mk = np.asarray(F.mask).astype(int); w = (F.x > b[0]) & (F.x < b[2]) & (F.y > b[1]) & (F.y < b[3]); p = den(np.vstack([east]), 20); near = np.flatnonzero(w & (cKDTree(p).query(np.c_[F.x, F.y], distance_upper_bound=60)[0] < 60)); print("3.0 cells beside the berm: sizes", dict(zip(*np.unique(F.size[near], return_counts=True))), "active", (mk[near] > 0).mean().round(2))
np.savez(f"{W}/lines.npz", east=east, north=north, dots=dots); print("structures lon/lat:", dict(zip(names, np.c_[LL.transform(*dots.T)].round(5).tolist())))
fig, ax = plt.subplots(figsize=(15, 14)); h = ax.imshow(g, extent=(b[0], b[2], b[1], b[3]), cmap="terrain", vmin=-.5, vmax=3.5); ax.plot(*east.T, "r-", lw=2); ax.plot(*north.T, "m-", lw=2); ax.plot(*dots.T, "ko", mfc="w"); [ax.annotate(n, q) for n, q in zip(names, dots)]; plt.colorbar(h, shrink=.6); ax.set_title("Pond Creek: berms (red, magenta) on the 2018 lidar, m NAVD88"); plt.tight_layout(); plt.savefig("logs/bed2026_finish_2026-12-28/pond_trace.png", dpi=60)
