"""Lowest pass from the ocean to within 50 m of each mark on the PIXELS of a bed raster (no cells): bisect the level, label the ground below it, ask if mark and sea share a label. Rotated rasters go through the affine."""
import sys, numpy as np, rasterio
from rasterio.windows import Window
from scipy.ndimage import label
M = {6121: (585722.259, 4456769.662, 4.176), 6122: (584326.809, 4453977.858, 3.139), 6123: (585102.709, 4453500.116, 3.536), 6124: (583978.367, 4452053.038, 3.2)}
name, tif = sys.argv[1:3]; r = rasterio.open(tif); inv = ~r.transform; C = [inv * p for p in ((582800, 4450500), (587300, 4450500), (582800, 4458500), (587300, 4458500))]; c0, r0 = int(min(c[0] for c in C)), int(min(c[1] for c in C)); w = Window(c0, r0, int(max(c[0] for c in C)) - c0, int(max(c[1] for c in C)) - r0)
z = r.read(1, window=w).astype("f4"); z[~np.isfinite(z) | (z == r.nodata) | (z < -90)] = np.nan; res = np.hypot(r.transform.a, r.transform.d)
rr, cc = np.mgrid[0:z.shape[0], 0:z.shape[1]]; T = r.transform; X = T.a * (cc + c0 + .5) + T.b * (rr + r0 + .5) + T.c; Y = T.d * (cc + c0 + .5) + T.e * (rr + r0 + .5) + T.f; sea = np.argmin(np.where(np.isnan(z), 1e9, (X - 587000) ** 2 + (Y - 4454500) ** 2))
lo, hi = {m: 0. for m in M}, {m: 8. for m in M}; near = {m: (X - v[0]) ** 2 + (Y - v[1]) ** 2 < 2500 for m, v in M.items()}; cache = {}
def lab(l):
    l = round(l, 3)
    if l not in cache: a, _ = label(z < l, np.ones((3, 3))); cache[l] = {m: bool((a[near[m]] == a.flat[sea]).any()) and a.flat[sea] > 0 for m in M}
    return cache[l]
for _ in range(9):
    for m in M:
        mid = (lo[m] + hi[m]) / 2
        if lab(mid)[m]: hi[m] = mid
        else: lo[m] = mid
print(name, f"pixel {res:.1f} m, window {z.shape}:", " | ".join(f"{m} pass {hi[m]:.2f} (obs {v[2]:.2f}, ground at mark {np.nanmedian(z[near[m]]):.2f})" for m, v in M.items()))
# the beach in front of 6121: highest pixel on each of 41 cross-shore lines, +-400 m along the coast
a, b, _ = M[6121]; cr = []
for s in range(-400, 401, 20): k = np.array([inv * (a + e, b + s) for e in np.arange(20, 220, 2)]); i, j = (k[:, 1] - r0).astype(int), (k[:, 0] - c0).astype(int); cr.append(np.nanmax(z[i, j]))
print(name, "crest between 6121 and the sea, per cross-shore line, +-400 m: lowest %.2f, p25 %.2f, median %.2f, highest %.2f" % tuple(np.percentile(cr, [0, 25, 50, 100])))
