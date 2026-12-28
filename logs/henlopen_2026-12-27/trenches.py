"""Where else BlueTopo digs a false trench: BlueTopo > 5 m below CUDEM, on CUDEM ground above -8 m, with BlueTopo itself > 4 m SHALLOWER within 100 m on some side whose CUDEM is DEEPER (a real channel is deep in both). 15 m lattice, per tile."""
import glob, sys, numpy as np, rasterio
from concurrent.futures import ProcessPoolExecutor
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
P = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2012/"; S = 15.
def tile(f):
    with rasterio.open(f) as b:
        l, bo, r, t = b.bounds; w, h = int((r - l) / S), int((t - bo) / S)
        if w < 20 or h < 20: return f, 0, None, 0
        tr = rasterio.transform.from_origin(l, t, S, S); B = b.read(1, out_shape=(h, w)).astype("f4"); B[(B == b.nodata) | (np.abs(B) > 1e3)] = np.nan; crs = b.crs
    C = np.full((h, w), np.nan, "f4")
    for d in ("data/elevation_v3/cudem_nj_v3.vrt", "data/elevation_v4/cudem_delaware_v4.vrt"):
        with rasterio.open(d) as s, WarpedVRT(s, crs=crs, transform=tr, width=w, height=h, src_nodata=s.nodata, nodata=-9999.) as v: c = v.read(1).astype("f4")
        c[np.abs(c) > 1e3] = np.nan; C = np.where(np.isfinite(C), C, c)
    n = 7; hit = np.zeros((h, w), bool); base = (B - C < -5) & (C > -8)
    for dy, dx in ((0, n), (n, 0), (0, -n), (-n, 0), (n, n), (-n, -n), (n, -n), (-n, n)):
        q = np.full_like(B, np.nan); c = q.copy(); y0, y1, x0, x1 = max(0, dy), h + min(0, dy), max(0, dx), w + min(0, dx); q[y0 - dy:y1 - dy, x0 - dx:x1 - dx] = B[y0:y1, x0:x1]; c[y0 - dy:y1 - dy, x0 - dx:x1 - dx] = C[y0:y1, x0:x1]
        hit |= base & (q - B > 4) & (c < C)
    k = np.argwhere(hit)
    if not len(k): return f, 0, None, 0
    from pyproj import Transformer
    u, inv, m = np.unique(k // 134, axis=0, return_inverse=True, return_counts=True); T = Transformer.from_crs(crs, 4326, always_xy=True); out = []
    for i in range(len(u)): g = k[inv.ravel() == i]; y, x = g.mean(0); lo = T.transform(*(tr * (x, y))); out.append((int(m[i]), lo, float((B - C)[g[:, 0], g[:, 1]].min())))
    return f, len(k), out, 1
if __name__ == "__main__":
    fs = [f for f in sorted(glob.glob(P + "r3_bluetopo_tiles/bt_*.tif")) if "_vint" not in f]
    with ProcessPoolExecutor(14) as ex: R = [q for r in ex.map(tile, fs) if r[2] for q in r[2]]
    R.sort(key=lambda q: -q[0]); print(len(fs), "tiles;", sum(q[0] for q in R), "pixels of 15 m in", len(R), "2 km blocks")
    for n, lo, d in R[:30]: print(f"{n:5d} px ({n * S * S / 1e4:6.1f} ha) at {lo[0]:.4f},{lo[1]:.4f}, up to {d:.1f} m below CUDEM")
