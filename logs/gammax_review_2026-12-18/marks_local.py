"""What the model does around the marks that carry the gammax loss (read-only; one map open at a time, face subsets).
Per mark: distance to the ocean (nearest face with zb < -3 m), faces within 75 m (bed, peak level per run), and the
hourly zs / hm0 at the wettest of those faces around the peak, for gammax 2 / 1.0 / 0.6."""

import json

import netCDF4 as nc
import numpy as np
import pyproj
from scipy.spatial import cKDTree

R = "/cache/home/tpj8/nj_bight_sfincs/"
D = "/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/"
z = np.load(R + "logs/snapwave_score_2026-12-17/out/edges_warm.npz")
cx, cy, size, zb = z["cx"], z["cy"], z["size"], z["zb"]
g = json.load(open(R + "data/validation_nj2/sandy_hwms_nj2.geojson"))
P = {str(f["properties"]["hwm_id"]): f for f in g["features"]}
tr = pyproj.Transformer.from_crs(4326, 32618, always_xy=True)
ids = ["6121", "6122", "6124", "6130", "6123", "6129", "6169", "6051", "6138", "6199"]
tree = cKDTree(np.c_[cx, cy])
oc = np.flatnonzero(np.isfinite(zb) & (zb < -3))
tree_o = cKDTree(np.c_[cx[oc], cy[oc]])
near = {}
for i in ids:
    lon, lat = P[i]["geometry"]["coordinates"][:2]
    x, y = tr.transform(lon, lat)
    n = np.array(tree.query_ball_point([x, y], 75))
    do, j = tree_o.query([x, y])
    near[i] = (x, y, n, do, oc[j], lon, lat)
allf = np.unique(np.concatenate([v[2] for v in near.values()]))
res = {}
for run in ["premier", "premier_gx10", "premier_gx06"]:
    d = nc.Dataset(D + run + "/sfincs_map.nc")
    d.set_auto_mask(False)
    zm = np.full(len(allf), -1e9)
    for k in range(d.dimensions["timemax"].size):
        a = d["zsmax"][k, :][allf]
        a[np.abs(a) > 1e3] = -1e9
        zm = np.maximum(zm, a)
    ts = {}
    for k in range(40, 56):
        ts[k] = (
            d["zs"][k, :][allf],
            d["hm0"][k, :][allf],
            d["snapwavedepth"][k, :][allf],
            d["hm0ig"][k, :][allf],
        )
    res[run] = (zm, ts)
    d.close()
pos = {f: j for j, f in enumerate(allf)}
for i in ids:
    x, y, n, do, jo, lon, lat = near[i]
    p = P[i]["properties"]
    print(
        f"\n=== HWM {i}  ({lat:.5f}, {lon:.5f})  obs {p['elev_m']:.2f} m  q{p['quality']}  '{p['description']}'  {p.get('note_kind') or ''}"
    )
    print(
        f"    distance to ocean (zb < -3 m face): {do:.0f} m, bearing-east offset {cx[jo] - x:+.0f} m; faces within 75 m: {len(n)}, size {np.unique(np.round(size[n]))}"
    )
    order = n[np.argsort(np.hypot(cx[n] - x, cy[n] - y))]
    print("    face: dist  dx(E+)   zb(min)   zsmax gx2 / gx1.0 / gx0.6")
    for f in order[:12]:
        v = [res[r][0][pos[f]] for r in res]
        print(
            f"         {np.hypot(cx[f] - x, cy[f] - y):4.0f} {cx[f] - x:+6.0f}  {zb[f]:7.2f}   "
            + " / ".join("  dry " if q < -1e8 else f"{q:6.2f}" for q in v)
        )
    f = order[0]
    print(
        f"    hourly at the nearest face (zb {zb[f]:.2f}): hour idx | zs gx2 gx1.0 gx0.6 | hm0 gx2 gx1.0 gx0.6 | hm0ig gx2 gx1.0 gx0.6"
    )
    for k in range(44, 53):
        zs = [res[r][1][k][0][pos[f]] for r in res]
        hm = [res[r][1][k][1][pos[f]] for r in res]
        ig = [res[r][1][k][3][pos[f]] for r in res]
        print(
            f"         {k}  | "
            + " ".join(f"{q:6.2f}" if abs(q) < 1e3 else "   dry" for q in zs)
            + " | "
            + " ".join(f"{q:5.2f}" for q in hm)
            + " | "
            + " ".join(f"{q:5.2f}" for q in ig)
        )
