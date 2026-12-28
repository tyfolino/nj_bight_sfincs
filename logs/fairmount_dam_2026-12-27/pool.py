"""Lidar water level above and below Fairmount Dam, and the model bed there (nj30, 2012 and 2026 rasters)."""
import glob, numpy as np, rasterio
from pyproj import Transformer
from pathlib import Path
P = {"pool 0.2 km above": (-75.1855, 39.9688), "pool 1 km above": (-75.1935, 39.9745), "just below": (-75.1815, 39.9645), "0.5 km below": (-75.1805, 39.9600)}
fs = sorted(set(glob.glob("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/**/*.tif", recursive=True) + glob.glob("/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/**/*.vrt", recursive=True) + ["data/elevation_modern_2026/modern_land_2026.tif"]))
for f in fs:
    try:
        with rasterio.open(f) as r:
            if r.dtypes[0] != "float32": continue
            t = Transformer.from_crs(4326, r.crs, always_xy=True); o = []
            for k, (lo, la) in P.items():
                x, y = t.transform(lo, la); v = np.array([q[0] for q in r.sample([(x + a, y + b) for a in (-20, 0, 20) for b in (-20, 0, 20)])]); v = v[(v != r.nodata) & (abs(v) < 1e4)]; o.append("   .  " if not v.size else f"{np.median(v):6.2f}")
            if any("." != q.strip() for q in o): print(" ".join(o), f.split("bed_rules_nj30/")[-1])
    except Exception as e: print("ERR", f, str(e)[:80])
