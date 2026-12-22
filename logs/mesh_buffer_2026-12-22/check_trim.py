"""Which of the tested b100 mesh's new cells does the trimmed buffer keep, and does it keep the time step? (~40 s)

A tested 50 m parent stays split if the trimmed polygon touches it (all-touched, 25 m) and its bed (25 m gate bed, 3 x 3) has ground below +1 m.
"""
import nj_sfincs  # noqa: F401
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from scipy import ndimage

import where_cost as w  # prints its own table first

a, new = w.a, w.new & (w.a["level"] == 4)
g = gpd.read_file("/scratch/tpj8/surf_zone_2026-12-22/refinement_nj3r_next.geojson")
buf = g[g.name.str.startswith("r3_built_low_buffer")]
print("buffer rows", len(buf), f"{buf.area.sum() / 1e6:.0f} km2, gate", buf.zmin.unique(), buf.zmax.unique())
with rasterio.open("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif") as s:
    z, T, inv = s.read(1), s.transform, ~s.transform
P = rasterize([(q, 1) for q in buf.geometry], z.shape, transform=T, dtype="uint8", all_touched=True).astype(bool)
low = ndimage.minimum_filter(np.where(np.isfinite(z) & (np.abs(z) < 500), z, 99), size=3) < 1.0
i = np.where(new)[0]
c, r = inv * (a["x"][i], a["y"][i])
r, c = r.astype(int), c.astype(int)
hit = P[r, c] & low[r, c]
par = (a["n"][i].astype("i8") - 1) // 2 * 10**6 + (a["m"][i].astype("i8") - 1) // 2
_, k = np.unique(par, return_inverse=True)
keep = np.bincount(k, hit)[k] > 0
print(f"kept {keep.sum():,d} of {len(i):,d} tested cells; net extra {keep.sum() * 0.75 / len(w.b['level']) * 100:.1f} % of the frozen mesh")
wet = a["mean"][i] < 0
print(f"of the tested cells with mean ground below 0 m, kept {keep[wet].mean() * 100:.1f} %")
dt = 25 / np.sqrt(9.81 * np.maximum(0.5 - a["zmin"][i], 0.1))
print("kept cells: deepest", round(float(a["zmin"][i][keep].min()), 1), "m; under 1.45 / 1.55 / 1.65 s:", [int((dt[keep] < q).sum()) for q in (1.45, 1.55, 1.65)],
      "| tested:", [int((dt < q).sum()) for q in (1.45, 1.55, 1.65)])
deep = ndimage.distance_transform_edt(~((z < -20) & (z > -500))) * 25  # m to water deeper than 20 m
lost = wet & ~keep
d = deep[r, c][lost]
print(f"wet cells dropped {lost.sum():,d}: within 125 m of >20 m water {(d <= 125).sum():,d}; the rest: polygon touches {(P[r, c][lost] & (d > 125)).sum():,d}, bed never below +1 m {(~low[r, c][lost] & (d > 125)).sum():,d}")
far = lost.copy(); far[lost] = d > 125
q = np.c_[a["x"][i][far], a["y"][i][far]] // 5000 * 5000
u, n = np.unique(q, axis=0, return_counts=True)
print("   where the rest are (5 km squares, count):", [(int(x), int(y), int(k)) for (x, y), k in sorted(zip(u, n), key=lambda t: -t[1])[:8]])
g1 = gpd.read_file("/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/refinement_b100.geojson")
b1 = g1[g1.name.str.startswith("r3_built_low_buffer")]
mk = lambda q: rasterize([(k, 1) for k in q.geometry], z.shape, transform=T, dtype="uint8").astype(bool)
P0, P1 = mk(buf), mk(b1)
F = far.copy()
dn, dt1 = (ndimage.distance_transform_edt(~p)[r, c][F] * 25 for p in (P0, P1))
print("the rest: distance to the TRIMMED polygon p50/p90/max", np.percentile(dn, (50, 90, 100)).round(), "| to the TESTED polygon", np.percentile(dt1, (50, 90, 100)).round())
print(f"   inside the tested polygon {(dt1 == 0).mean() * 100:.0f} %; ground of tested-only polygon pixels below +1 m: {(P1 & ~P0 & (z < 1)).sum():,d} of {(P1 & (z < 1)).sum():,d} px")
lb, nl = ndimage.label(P1 & ~P0 & (z < 1) & (deep > 125), structure=np.ones((3, 3)))
print("   patch sizes [px] of those p50/p90/max:", np.percentile(np.bincount(lb.ravel())[1:], (50, 90, 100)))
