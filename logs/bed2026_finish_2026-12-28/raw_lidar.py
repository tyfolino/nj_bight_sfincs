"""The raw 2026-bed lidar at the two sites (what R2 was offered), where R2 took it, and the mapped-water mask that refused it."""
import json, numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from pathlib import Path
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = Path("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2026"); src = json.load(open(P / "r2_sources.json")); C = "EPSG:26918"
def grid(f, b, res, how=Resampling.average, scale=1.0):
    h, w = int((b[3] - b[1]) / res), int((b[2] - b[0]) / res); out = np.full((h, w), np.nan)
    with rasterio.open(f) as r: reproject(rasterio.band(r, 1), out, dst_transform=from_origin(b[0], b[3], res, res), dst_crs=C, dst_nodata=np.nan, resampling=how, init_dest_nodata=True)
    out[(out < -90) | (out > 900)] = np.nan; return out * scale
for s, (lo, res) in {"long_slip": ((-74.0365, 40.7315, -74.0245, 40.7355), 1.0), "pond_creek": ((-74.972, 38.936, -74.940, 38.962), 3.0)}.items():
    b = transform_bounds(4326, C, *lo); layers = []
    for q in src:
        try: a = grid(q["vrt"], b, res, scale=q["factor"])
        except Exception as e: continue
        if np.isfinite(a).mean() > .02: layers.append((f"{q['name']} {q['year']}", a)); v = a[np.isfinite(a)]; print(f"{s:10s} {q['name']:24s} {q['year']} covers {np.isfinite(a).mean():.2f} min/med/max {np.round([v.min(), np.median(v), v.max()], 2)}")
    t = grid(P / "r2_lidar.tif", b, res, Resampling.nearest); layers.append(("taken by R2", t))
    n = min(len(layers), 5); layers = layers[:n - 1] + layers[-1:]; fig, ax = plt.subplots(n, 1, figsize=(15, (6.0 if s == "long_slip" else 13) * n))
    for a, (k, z) in zip(np.atleast_1d(ax), layers): i = a.imshow(z, extent=(b[0], b[2], b[1], b[3]), cmap="terrain", vmin=-1, vmax=4); a.set_title(f"{s}: {k} (m NAVD88)"); plt.colorbar(i, ax=a, shrink=.7); a.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(f"logs/bed2026_finish_2026-12-28/raw_{s}.png", dpi=60); plt.close(); np.savez_compressed(f"/scratch/tpj8/bed2026_{s}.npz", b=b, res=res, **{k.replace(" ", "_"): z for k, z in layers})
