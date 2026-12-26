"""The edge rule's level: NACCS Sandy peak (NAVD88, nearest wet save point) + 3 m, as a 100 m raster.

The nj3r edge rule (methods paragraph: "landward edge cells below the fill level ... are closed, and higher ones
drain freely") needs the fill level wherever the mesh has an edge. It is the same field the flood fill used
(`flood_fill_domain.py` section 2, saved as `WL` in its npz), plus the same +3 m. Written at 100 m (every 4th
25 m pixel, 12.5 m from the block centre): the field is piecewise constant between NACCS save points, so only
the Voronoi borders move, by one pixel.

Run after flood_fill_domain.py:  python fill_level_nj3.py
Writes data/nj3r_design/fill_level_nj3r.tif (float32, EPSG:32618, m NAVD88).
"""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import Affine

ROOT = Path(__file__).resolve().parents[3]
SCR = Path("/scratch/tpj8/grid_rules_2026-12-20_rulebed")
OUT = ROOT / "data" / "nj3r_design" / "fill_level_nj3r.tif"
RISE = 3.0  # the flood fill's +3 m

d = np.load(SCR / "flood_fill_arrays_dilate.npz")
WL, T = d["WL"], Affine(*d["T"])
assert abs(T.a - 25.0) < 1e-6 and T.b == 0 and T.d == 0, T
lev = (WL[1::4, 1::4] + RISE).astype("float32")
T100 = Affine(100.0, 0.0, T.c, 0.0, -100.0, T.f)
OUT.parent.mkdir(parents=True, exist_ok=True)
tmp = OUT.with_suffix(".tmp.tif")
with rasterio.open(tmp, "w", driver="GTiff", width=lev.shape[1], height=lev.shape[0], count=1, dtype="float32",
                   crs="EPSG:32618", transform=T100, compress="deflate", predictor=3) as dst:
    dst.write(lev, 1)
    dst.update_tags(what="NACCS Sandy peak (nearest wet save point, NAVD88) + 3 m: the nj3r edge-rule level",
                    source="logs/grid_rules_2026-12-20_rulebed/step1/fill_level_nj3.py from flood_fill_domain.py WL")
tmp.replace(OUT)
print(f"wrote {OUT}  {lev.shape[1]} x {lev.shape[0]} at 100 m; level p5/p50/p95 "
      f"{np.percentile(lev, [5, 50, 95]).round(2)} m NAVD88")
