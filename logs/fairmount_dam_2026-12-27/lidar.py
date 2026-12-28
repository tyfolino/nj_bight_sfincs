import numpy as np, rasterio
from pyproj import Transformer
T = Transformer.from_crs(4326, 32618, always_xy=True)
D = [(-75.18823, 39.96759), (-75.18807, 39.96766), (-75.18787, 39.96764), (-75.18598, 39.96715), (-75.18465, 39.96681), (-75.18456, 39.96699), (-75.18365, 39.96676), (-75.18338, 39.96673)]
P = np.array([T.transform(*p) for p in D]); 
e = lambda a, b, L: b + (b - a) / np.hypot(*(b - a)) * L
P = np.vstack([e(P[2], P[0], 100), P, e(P[4], P[7], 100)])
s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; print("vertex chainage", s.round().tolist())
q = np.arange(0, s[-1], 10); X = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]; B = "/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2012/"
import glob
for f in (B + "vrt_r2/ned19_pa_northeast_2010.vrt", B + "vrt_r2/usgs_dvrpc_2015.vrt", B + "pass1.tif", *glob.glob("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/subgrid/dep_subgrid_lev4.tif")):
    try:
        with rasterio.open(f) as r:
            t = Transformer.from_crs(32618, r.crs, always_xy=True); m = lambda x, y: next(r.sample([t.transform(x, y)]))[0]
            nv = np.array([1, 0]); print(f.split("/")[-1], [round(float(max(m(x + a, y + b) for a in (-6, 0, 6) for b in (-6, 0, 6))), 1) for x, y in X])
    except Exception as ex: print(f, ex)
