"""Independent re-read of Fable's cut runs: top speed (depth > 1 m) within 1.5 km of the jet point used in storm_read.py, per run; median hour too."""
import numpy as np
from pyproj import Transformer
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.088, 38.800)
for n in "fr_base fr_t1 fr_s500 fr_s1000 fr_s1250 shift1500 fr_s2250 shift3000 fr_s1500w fr_s3000w fr_s1500i fr_s3000i".split():
    d = np.load(f"/scratch/tpj8/henlopen_2026-12-27/fr_fable_npz/c_{n}.npz"); s = np.nan_to_num(np.where((d["zs"] - d["z_zmin"] > 1) & (d["mask"] > 0), np.hypot(d["u"], d["v"]), 0)); r = np.hypot(d["x"] - X, d["y"] - Y)
    a, b = s[:, r < 1500].max(1), s[:, r >= 1500].max(1); print(f"{n:10s} hours {len(a)} | cape top {a.max():5.1f} (h {18 + a.argmax()}) median hour {np.median(a):4.1f} | 1.5-9 km top {b.max():5.1f} (h {18 + b.argmax()}), cell-hours > 4: {(s[:, r >= 1500] > 4).sum()}")
