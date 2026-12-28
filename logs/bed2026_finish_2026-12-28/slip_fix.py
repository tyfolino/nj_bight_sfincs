"""Long Slip in the 2026 bed: a dated 'filled since the water map' polygon in which R2 takes the 2024 lidar although the map says water.
Writes a patched r2_lidar.tif + r2_lidar_src.tif into a TEST product folder (everything else linked) and composes the bed before / after with the bed's own code."""
import json, os, shutil, sys
from pathlib import Path
import numpy as np, rasterio
sys.path[:0] = [".", "scripts"]
import nj_sfincs  # noqa
from nj_sfincs import subgrid_compose as sc
from rasterio.windows import from_bounds, bounds as wb
from rasterio.warp import reproject, Resampling
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from scipy import ndimage as nd
import geopandas as gpd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
L = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2026"); T = Path("/scratch/tpj8/bed2026_slip_test/products"); T.mkdir(parents=True, exist_ok=True)
for p in L.iterdir():
    q = T / p.name
    if q.is_symlink() or q.exists(): q.unlink() if not q.is_dir() or q.is_symlink() else None
    q.symlink_to(p.resolve())
box = (581100.0, 4509590.0, 582000.0, 4509740.0)  # the canal's reach of the yard, EPSG of the product
Q = json.load(open(L / "r2_sources.json")); s = next(q for q in Q if q["name"] == "usgs_nj_ne6county")
with rasterio.open(L / "r2_lidar.tif") as r:
    w = from_bounds(*box, r.transform).round_offsets().round_lengths(); tr = r.window_transform(w); a = r.read(1, window=w); nod, crs = r.nodata, r.crs; shape = a.shape
print("product", crs, "nodata", nod, "window", w)
miss = ~np.isfinite(a) | (a == nod); lid = np.full(shape, np.nan, "f4")
with rasterio.open(s["vrt"]) as r: reproject(rasterio.band(r, 1), lid, dst_transform=tr, dst_crs=crs, dst_nodata=np.nan, resampling=Resampling.average)
water = sc.water_on(L.parents[1] / "masks/water_all.gpkg", shape, tr)
take = miss & water & (lid >= 1.0); l, n = nd.label(nd.binary_closing(take, iterations=1) & miss & (lid >= 1.0)); k = int(np.bincount(l.ravel())[1:].argmax()) + 1; take = l == k
print("taken:", take.sum(), "px =", take.sum() * 9, "m2; ground p5/50/95", np.percentile(lid[take], [5, 50, 95]).round(2), "| other refused dry patches in the window:", sorted((np.bincount(l.ravel())[1:] * 9).tolist(), reverse=True)[1:6])
for f, v in (("r2_lidar.tif", lid), ("r2_lidar_src.tif", s["src_value"])):
    (T / f).unlink(); shutil.copyfile((L / f).resolve(), T / f); os.chmod(T / f, 0o644)
    with rasterio.open(T / f, "r+") as r: x = r.read(1, window=w); x[take] = v[take] if f == "r2_lidar.tif" else v; r.write(x, 1, window=w)
# R7 dug two old crossings of the canal: nothing is crossed there any more
for f in ("r7_crossings.tif", "r7_crossings_src.tif"):
    (T / f).unlink(); shutil.copyfile((L / f).resolve(), T / f); os.chmod(T / f, 0o644)
    with rasterio.open(T / f, "r+") as r:
        assert r.transform == rasterio.open(L / "r2_lidar.tif").transform; x = r.read(1, window=w); hit = take & np.isfinite(x) & (x != 0); x[take] = r.nodata if r.nodata is not None else 0; r.write(x, 1, window=w); print(f, "nodata", r.nodata, "cleared", hit.sum(), "px")
B = (581100.0, 4509500.0, 582245.0, 4509860.0); g = from_origin(B[0], B[3], 3.0, 3.0); sh = (int((B[3] - B[1]) / 3), int((B[2] - B[0]) / 3)); out = {}
for k_, d in (("before", L), ("after", T)): out[k_] = sc.compose_on(g, sh, sc.rule_sources("2026", d))[:2]
z0, z1 = out["before"][0], out["after"][0]; src = out["after"][1]; ch = ~np.isclose(z0, z1, equal_nan=True); print("changed pixels", ch.sum(), "=", ch.sum() * 9, "m2; change p5/50/95", np.percentile((z1 - z0)[ch], [5, 50, 95]).round(2))
row = lambda x: None; m = np.zeros(sh, bool); yy, xx = np.nonzero(take); X = tr.c + (xx + .5) * 3; Y = tr.f - (yy + .5) * 3; j = ((X - B[0]) / 3).astype(int); i = ((B[3] - Y) / 3).astype(int); ok = (i >= 0) & (i < sh[0]) & (j >= 0) & (j < sh[1]); m[i[ok], j[ok]] = True
print("inside the fill, final bed: before p5/50/95", np.nanpercentile(z0[m], [5, 50, 95]).round(2), "after", np.nanpercentile(z1[m], [5, 50, 95]).round(2), "| still below 0.7 m:", int((z1[m] < .7).sum()), "px, from sources", dict(zip(*np.unique(src[m & (z1 < .7)], return_counts=True))))
fig, ax = plt.subplots(2, 1, figsize=(15, 13))
for q, z, t in zip(ax, (z0, z1), ("2026 bed as built", "2026 bed with the 2023 fill")): h = q.imshow(z, extent=(B[0], B[2], B[1], B[3]), cmap="terrain", vmin=-2, vmax=5); q.set_title(t + " (m NAVD88)"); plt.colorbar(h, ax=q, shrink=.8)
plt.tight_layout(); plt.savefig("logs/bed2026_finish_2026-12-28/slip_fix.png", dpi=60)
