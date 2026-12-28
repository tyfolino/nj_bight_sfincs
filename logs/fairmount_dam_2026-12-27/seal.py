"""Does the dam seal the Schuylkill? Sea level at which water below the dam reaches the pool, with and without the line (engine's own link rule)."""
import os, runpy, sys
import numpy as np
D = sys.argv[1]; os.makedirs("/tmp/seal", exist_ok=True); os.chdir("/tmp/seal")
W = D + "/sfincs.weir" if "--count" in sys.argv else "/cache/home/tpj8/nj_bight_sfincs/logs/fairmount_dam_2026-12-27/fairmount_dam.weir"
COUNT = "--count" in sys.argv; sys.argv = ["x", D]; g = runpy.run_path("/cache/home/tpj8/nj_bight_sfincs/logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py")
kept, height = g["engine"](W)[:2]; print("links in", W.split("/")[-1], len(kept), flush=True); COUNT and sys.exit(0); nm, nmu, zu, fx, fy, act = (g[k] for k in ("nm", "nmu", "uv_zmin", "fx", "fy", "active"))
from pyproj import Transformer
T = Transformer.from_crs(4326, 32618, always_xy=True); x0, y0 = T.transform(-75.29, 39.90); x1, y1 = T.transform(-75.14, 40.05)
box = act & (fx > x0) & (fx < x1) & (fy > y0) & (fy < y1); L = np.flatnonzero(box[nm] & box[nmu])
near = lambda lo, la: int(np.argmin(np.where(box & (g["z_zmin"] < -2), np.hypot(fx - T.transform(lo, la)[0], fy - T.transform(lo, la)[1]), 1e12)))
a, b = near(-75.1815, 39.9640), near(-75.1865, 39.9705); print("below", a, "pool", b)
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
crest = zu.astype(float).copy(); k = np.array(sorted(kept)); hc = crest.copy(); hc[k] = np.maximum(hc[k], [height[u] for u in k])
ids = np.flatnonzero(box); loc = np.full(fx.size, -1); loc[ids] = np.arange(ids.size); nb = ids.size; ia, ib, at, bt = loc[nm[L]], loc[nmu[L]], loc[a], loc[b]
for lab, c in (("without weirs", crest), ("with weirs + dam", hc)):
    e, w = -8.0, 9.0                                   # bisect: joined at w, not at e
    while w - e > 0.005:
        lev = (e + w) / 2; o = c[L] < lev
        _, cc = connected_components(coo_matrix((np.ones(o.sum()), (ia[o], ib[o])), shape=(nb, nb)), directed=False)
        if cc[at] == cc[bt]: w = lev
        else: e = lev
    print(f"{lab}: pool reached at {w:.2f} m", flush=True)
new = [u for u in k if abs(height[u] - 3.07) < .4 and np.hypot(fx[nm[u]] - T.transform(-75.1865, 39.9672)[0], fy[nm[u]] - T.transform(-75.1865, 39.9672)[1]) < 400]; print("dam links near the spillway crest", len(new), "of", len(kept))
