"""Pond Creek berms: fit NJDEP's slide map (2024-02-08, north-up web map) to OSM roads and shoreline, trace the project line, check the length."""
import json, sys, numpy as np
from PIL import Image
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from pyproj import Transformer
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
W = "/scratch/tpj8/higbee_docs_2026-12-28"; I = np.asarray(Image.open(f"{W}/slide_map.webp").convert("RGB")).astype(int); d = json.load(open(f"{W}/osm/roads2.json")); M = Transformer.from_crs(4326, 3857, always_xy=True); U = Transformer.from_crs(3857, 32618, always_xy=True)
def dens(l, s=8.0):
    p = np.array(l); q = [p[:1]]
    for a, b in zip(p[:-1], p[1:]): n = max(1, int(np.hypot(*(b - a)) / s)); q.append(a + (b - a) * np.arange(1, n + 1)[:, None] / n)
    return np.vstack(q)
L = [(w["tags"].get("name", "coastline"), np.array(M.transform([p["lon"] for p in w["geometry"]], [p["lat"] for p in w["geometry"]])).T) for w in d["elements"]]
# shoreline pixels: the first bright (sand) pixel right of the bay along rows, and below the point along columns
sand = (I.min(2) > 165) & (np.ptp(I, axis=2) < 45); S = []
for y in range(590, 850): 
    x = np.flatnonzero(sand[y, 150:330]); S += [(150 + x[0], y)] if x.size > 3 else []
for y in range(25, 80):
    x = np.flatnonzero(sand[y, 270:330]); S += [(270 + x[0], y)] if x.size > 3 else []
for x in range(330, 600, 3):
    y = np.flatnonzero(sand[820:900, x]); S += [(x, 820 + y[-1])] if y.size > 3 else []
S = np.array(S, float); coast = np.vstack([dens(g) for n, g in L if n == "coastline"]); t = cKDTree(coast)
C = [((333, 621), (-74.961585, 38.942489)), ((331, 838), (-74.9605178, 38.9317927)), ((818, 178), (-74.9336616, 38.963054))]  # read off the slide
P = np.array([c[0] for c in C], float); G = np.array([M.transform(*c[1]) for c in C]); fwd = lambda v, p: np.c_[v[0] + v[2] * p[:, 0], v[1] - v[2] * p[:, 1]]
v0 = least_squares(lambda v: (fwd(v, P) - G).ravel(), [G[0, 0] - 5 * 333, G[0, 1] + 5 * 621, 5.0], x_scale=[1e3, 1e3, 1]).x; print("control points alone: %.3f mercator m/px, misses (px)" % v0[2], ((fwd(v0, P) - G) / v0[2]).round(1).tolist())
v = least_squares(lambda v: np.r_[t.query(fwd(v, S))[0] / 10, ((fwd(v, P) - G) / 60).ravel()], v0, loss="soft_l1", x_scale=[1e3, 1e3, 1]).x; r = t.query(fwd(v, S))[0]
k = np.cos(np.radians(38.95)); print("with the shoreline: %.3f m/px on the ground; shoreline misses p50/p90 %.0f / %.0f m (n %d); control misses (px) %s" % (v[2] * k, *(np.percentile(r, [50, 90]) * k), len(S), ((fwd(v, P) - G) / v[2]).round(1).tolist()))
yel = (I[..., 0] > 200) & (I[..., 1] > 190) & (I[..., 2] < 90); yel[:, 520:] = False; yel[:300] = False; np.savez(f"{W}/fit.npz", v=v, yel=yel)
fig, ax = plt.subplots(figsize=(16, 17)); ax.imshow(I.astype("uint8"))
for n, g in L: ax.plot((g[:, 0] - v[0]) / v[2], (v[1] - g[:, 1]) / v[2], "-", c="cyan" if n == "coastline" else "magenta", lw=1)
ax.set_xlim(0, 892); ax.set_ylim(947, 0); plt.tight_layout(); plt.savefig(f"{H}/pond_fit.png" if (H := "logs/bed2026_finish_2026-12-28") else "", dpi=60)
